// The window. All decisions are made by the backend (app/core); this file shows them.
(function () {
  'use strict';
  const tauri = window.__TAURI__;
  const invoke = tauri.core.invoke;
  const dialog = tauri.dialog;
  const View = window.View;
  const Welcome = window.Welcome || { title: 'Welcome to Gunkata', paragraphs: [], signoff: '', buttons: { star: 'Star on GitHub', tip: 'Leave a tip', start: 'Get started' }, notice: '' };

  const state = {
    page: 'device',
    overview: null,       // settings and the tools found on this computer
    devices: null,
    serial: '',
    library: null,
    libraryError: null,
    filters: { kit: 'all', tag: '', difficulty: '', audio: 'all', minSeconds: 0, maxSeconds: 0, query: '' },
    sort: 'newest',
    level: null,          // the library entry being looked at
    review: null,         // the submission being looked at on the Maintainer page
    song: null,           // the song dialog, when it is open: { context, plan, failure, installing, note, error, never }
    job: null,            // { kind, steps, running, result, error, context }
    images: new Map(),
    submit: { draft: null, working: false, note: '', result: null, error: null },
    update: null,         // what the backend knows about updates: { phase, available, last_error, ... }
    updateLater: '',      // the version the user said "Later" to; the banner stays away until a newer one or the next start
    updateNotes: false,   // "What's new" is open
  };
  const ROW_HEIGHT = 312;   // one row of cards in the library, in pixels (style.css: .card)
  const CARD_WIDTH = 214;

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
    // A headset that did not pass the ownership check: the one plain sentence, the reason smaller, and a way to look again.
    const blocked = known && error.code === 'ownership';
    return h('div', { class: 'panel error', role: 'alert' },
      h('p', null, h('strong', null, known ? error.message : 'Something went wrong: ' + String(error))),
      known && error.hint ? h('p', blocked ? { class: 'reason' } : null, error.hint) : null,
      blocked ? h('div', { class: 'row' }, button('Re-check', recheck)) : null, extra || null);
  }

  // The ownership check of the headset in use, when it did not pass: installs and patches are blocked.
  function blockedReport() {
    const device = headset();
    return device && device.ownership && !device.ownership.ok ? device.ownership : null;
  }

  function ownershipBox() {
    const report = blockedReport();
    return report ? h('div', { id: 'ownership-block' }, errorBox({ code: 'ownership', message: report.message, hint: report.reason })) : null;
  }

  // "Re-check": ask the headset again. A refusal that no longer applies is cleared.
  async function recheck() {
    try {
      state.devices = await invoke('devices');
      state.serial = View.pickHeadset(state.devices.devices, state.serial);
      state.deviceError = null;
    } catch (error) {
      state.deviceError = error;
    }
    if (state.job && !state.job.running && state.job.error && state.job.error.code === 'ownership' && !blockedReport()) state.job = null;
    updateChip();
    if (state.page === 'modkit') return loadModkit();
    return rerender();
  }

  function toolLine(status) {
    return h('div', { class: 'panel' },
      h('div', { class: 'row spread' }, h('strong', null, status.name),
        h('span', { class: 'status ' + (status.found ? 'ok' : 'bad') }, status.found ? 'Found' : 'Not found')),
      status.found ? h('p', { class: 'mono' }, status.path + '  (' + status.version + ')') : h('p', null, status.problem),
      status.help.length ? h('ol', null, status.help.map((step) => h('li', null, step))) : null);
  }

  function image(path, className, review) {
    const node = h('img', { class: className || '', alt: '' });
    if (!path) return h('div', { class: 'nocover ' + (className || '') });
    const key = (review ? 'review:' : '') + path;
    if (state.images.has(key)) node.src = state.images.get(key);
    else invoke('library_image', { path, review: !!review }).then((url) => { state.images.set(key, url); node.src = url; }).catch(() => {});
    return node;
  }

  function openUrl(url) {
    return invoke('open_url', { url }).catch((error) => { state.linkError = error; rerender(); });
  }

  function page(name) {
    return document.getElementById('page-' + name);
  }

  function show(name) {
    state.page = name;
    for (const tab of document.querySelectorAll('.tab')) tab.classList.toggle('current', tab.dataset.page === name);
    for (const section of document.querySelectorAll('.page')) section.classList.toggle('current', section.id === 'page-' + name);
    ({ setup: loadSetup, device: loadDevices, library: loadLibrary, installed: loadInstalled, modkit: loadModkit, settings: renderSettings,
      submit: renderSubmit, maintainer: loadMaintainer, about: renderAbout })[name]();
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
    state.job = { kind, steps: [], running: true, result: null, error: null, errorActions, context: request && request.context };
    if (request && request.context) request = Object.assign({}, request, { context: undefined });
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
    if (state.job.kind !== 'install') return loadModkit();
    // A send that failed over its song goes back to the one dialog, with the reason at its top.
    const failure = View.songFailure(state.job.error);
    if (failure && state.job.context) return openSongDialog(state.job.context, failure);
    rerender();
  });

  const busy = () => !!(state.job && state.job.running);

  function rerender() {
    ({ setup: renderSetup, device: renderDevices, library: renderLibrary, installed: () => {}, modkit: renderModkit, settings: () => {},
      submit: renderSubmit, maintainer: renderMaintainer, about: () => {} })[state.page]();
    renderSongDialog();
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
      device.usable ? gameLine : h('div', null, h('p', null, device.problem), h('p', null, device.fix)),
      device.ownership && !device.ownership.ok
        ? errorBox({ code: 'ownership', message: device.ownership.message, hint: device.ownership.reason }) : null);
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
      ownershipBox(),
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
    const kit = level.requires.length
      ? level.requires.map((feature) => h('span', { class: 'tag kit', title: feature }, View.featureName(feature)))
      : [h('span', { class: 'tag' }, 'stock game')];
    return kit.concat((level.tags || []).map((tag) => h('span', { class: 'tag theme' }, tag)),
      level.audio_included ? [h('span', { class: 'tag good' }, 'audio included')] : []);
  }

  function rating(level) {
    return (state.library && state.library.ratings && state.library.ratings.levels[level.slug]) || null;
  }

  function openLevel(level) {
    state.level = level;
    state.linkError = null;
    if (!busy()) state.job = null;
    renderLibrary();
    const scroller = document.querySelector('main');
    if (scroller) scroller.scrollTop = 0;
  }

  // ---- sending: one click, and one dialog when the song is not on this computer yet

  // What is being sent: a library level, or a submission under review (then `review` is its folder).
  function contextOf(level, review) {
    return { slug: level.slug, level, review: review ? review.folder : null };
  }

  function sendRequest(context, extra) {
    return Object.assign({ slug: context.slug, audio: '', serial: state.serial, ignore_requirements: false, replace_existing: false,
      review: context.review, context }, extra || {});
  }

  function startSend(context, extra) {
    state.song = null;
    startJob('install', sendRequest(context, extra), (error) => {
      if (error.code === 'needs_modkit') {
        return h('div', { class: 'row' }, button('Open the Mod kit page', () => show('modkit'), 'action'),
          button('Send anyway', () => startSend(context, Object.assign({}, extra, { ignore_requirements: true }))));
      }
      if (error.code === 'already_installed') {
        return h('div', { class: 'row' }, button('Replace', () => startSend(context, Object.assign({}, extra, { replace_existing: true })), 'action'));
      }
      return null;
    });
  }

  const AUDIO_FILTERS = [{ name: 'Audio', extensions: ['mp3', 'ogg', 'flac', 'wav', 'm4a', 'aac', 'aiff'] }];

  async function pickFile() {
    return dialog.open({ multiple: false, title: 'Choose your copy of the song', filters: AUDIO_FILTERS });
  }

  // "Send to headset". The backend says how the song would be had; only when it cannot be had does the app ask.
  async function send(context, extra) {
    state.linkError = null;
    let plan;
    try {
      plan = await invoke('song_plan', { slug: context.slug, review: context.review });
    } catch (error) {
      state.job = { kind: 'install', steps: [], running: false, result: null, error, context };
      return rerender();
    }
    const decision = View.songDecision(plan, state.overview.settings);
    if (decision === 'go') return startSend(context, extra);
    if (decision === 'pick') {
      const picked = await pickFile();
      return picked ? startSend(context, Object.assign({}, extra, { audio: picked })) : undefined;
    }
    state.song = { context, plan, extra: extra || {}, failure: null, never: false };
    renderSongDialog();
  }

  async function openSongDialog(context, failure) {
    let plan = { mode: 'ask', source_url: '', helper_found: false };
    try { plan = await invoke('song_plan', { slug: context.slug, review: context.review }); } catch (error) { /* the dialog still offers a file */ }
    state.song = { context, plan, extra: {}, failure, never: false };
    rerender();
  }

  async function saveChoice(choice) {
    state.overview.settings.song_choice = choice;
    try { await invoke('save_settings', { settings: state.overview.settings }); } catch (error) { /* asked again next time */ }
  }

  // The dialog's file half: a chosen or dropped file is used at once; the tick makes that the standing answer.
  async function useFile(path) {
    const song = state.song;
    if (!song || !path) return;
    if (song.never) await saveChoice('manual');
    startSend(song.context, Object.assign({}, song.extra, { audio: path }));
  }

  async function installHelper(action) {
    const song = state.song;
    song.installing = true;
    song.error = null;
    song.note = 'Starting';
    renderSongDialog();
    try {
      state.overview.song_helper = await invoke('song_helper', { action: action || 'install' });
      await saveChoice('helper');
      startSend(song.context, song.extra);
    } catch (error) {
      song.installing = false;
      song.error = error;
      renderSongDialog();
    }
  }

  function closeSongDialog() {
    state.song = null;
    renderSongDialog();
  }

  function renderSongDialog() {
    const root = document.getElementById('overlay');
    if (!root) return;
    const song = state.song;
    root.classList.toggle('open', !!song);
    if (!song) return root.replaceChildren();
    const level = song.context.level;
    const link = song.plan.source_url;
    const failure = song.failure;
    const helper = state.overview.song_helper || {};
    const never = h('input', { type: 'checkbox', id: 'song-never', checked: !!song.never });
    never.addEventListener('change', () => { song.never = never.checked; });
    const pageUrl = level.page;
    const helperHalf = failure ? null : h('div', { class: 'half', id: 'song-helper-half' },
      h('h3', null, 'Install the helper'),
      link ? h('p', null, 'Gunkata fetches each song from the link its level was built with. That needs a small free helper (yt-dlp). Gunkata will fetch songs for you from now on.')
        : h('p', null, 'This level has no link to its recording yet, so there is nothing to fetch. Add the file yourself.'),
      link && helper.installable === false ? h('p', { class: 'small muted' }, 'There is no helper for this kind of computer. If you install yt-dlp yourself, the app will find it.') : null,
      song.installing ? h('p', { 'aria-live': 'polite' }, (song.note || 'Working') + '…') : null,
      song.error ? errorBox(song.error) : null,
      link ? h('div', { class: 'row' }, button('Install', () => installHelper('install'), 'action', song.installing || helper.installable === false)) : null,
      link ? h('p', { class: 'small muted' }, 'It is downloaded from the yt-dlp project, checked, and kept outside the app. You can remove it in Settings. You are responsible for having the right to the audio you fetch.') : null);
    const manualHalf = h('div', { class: 'half', id: 'song-manual-half' },
      h('h3', null, 'Get it yourself'),
      link ? h('p', null, 'The level was built with this recording:') : h('p', null, 'Use your own file of ' + (View.songLine(level) || 'the song') + ' (' + View.clock(level.duration_seconds) + ').'),
      link ? h('p', { class: 'mono link' }, link) : null,
      link ? h('div', { class: 'row' }, button('Open link', () => openUrl(link))) : null,
      h('div', { class: 'drop', id: 'song-drop' }, h('p', null, 'Drop the song file here'), button('Choose file…', async () => useFile(await pickFile()), failure || !link ? 'action' : 'plain')),
      h('p', { class: 'small muted' }, 'The app checks it is the same recording and lines it up. Your file is not changed.'));
    root.replaceChildren(h('div', { class: 'dialog', role: 'dialog', 'aria-modal': 'true', 'aria-labelledby': 'song-title' },
      h('h2', { id: 'song-title' }, failure ? 'The song could not be fetched' : 'This level needs its song'),
      failure ? h('div', { class: 'panel error', role: 'alert', id: 'song-reason' }, h('p', null, h('strong', null, failure.reason)),
        failure.detail ? h('p', { class: 'small' }, failure.detail) : null,
        h('div', { class: 'row' },
          failure.update ? button(song.installing ? 'Updating…' : 'Update the helper and try again', () => installHelper('update'), 'plain', song.installing) : null,
          failure.retry ? button('Try again', () => startSend(song.context, song.extra)) : null,
          failure.report && pageUrl ? button('Report this level’s link as broken', () => openUrl(pageUrl)) : null),
        song.error ? errorBox(song.error) : null) : null,
      h('div', { class: 'halves' + (failure ? ' one' : '') }, helperHalf, manualHalf),
      h('div', { class: 'row spread' },
        failure ? h('span') : h('label', { class: 'inline', for: 'song-never' }, never, ' Don’t ask again — I’ll always add files myself'),
        button('Cancel', closeSongDialog))));
  }

  // A file dropped on the window: into the open dialog, or onto the level being looked at.
  function droppedFile(paths) {
    const path = (paths || [])[0];
    if (!path || busy() || blockedReport()) return;
    if (state.song) return useFile(path);
    if (state.page === 'library' && state.level) return startSend(contextOf(state.level), { audio: path });
    if (state.page === 'maintainer' && state.review) return startSend(contextOf(state.review.level, state.review), { audio: path });
    return undefined;
  }

  // One bar and a plain stage name. The step-by-step details stay out of the way unless something fails.
  function sendPanel(context) {
    const job = state.job;
    if (!job || job.kind !== 'install' || !job.context || job.context.slug !== context.slug || job.context.review !== context.review) return null;
    const progress = View.sendProgress(job.steps);
    const fill = h('div', { class: 'fill ' + progress.state });
    fill.style.width = progress.percent + '%';
    return h('div', { class: 'panel', 'aria-live': 'polite', id: 'send-panel' },
      job.running || job.result ? h('div', { class: 'bar', role: 'progressbar', 'aria-valuenow': String(progress.percent), 'aria-valuemin': '0', 'aria-valuemax': '100' }, fill) : null,
      job.running ? h('p', { id: 'send-stage' }, progress.label + '…') : null,
      job.running ? h('div', { class: 'row' }, button(job.cancelling ? 'Stopping…' : 'Cancel', cancelJob, 'plain', job.cancelling)) : null,
      job.result ? h('div', { class: 'panel success' }, h('p', null, h('strong', null, job.result.message))) : null,
      job.error && !View.songFailure(job.error) ? errorBox(job.error, job.errorActions ? job.errorActions(job.error) : null) : null,
      job.error && View.songFailure(job.error) && !state.song ? errorBox(job.error, h('div', { class: 'row' }, button('Add the song…', () => openSongDialog(context, View.songFailure(job.error)), 'action'))) : null);
  }

  async function saveZip(context) {
    const target = await dialog.save({ title: 'Save the level ZIP', defaultPath: context.level.title + '.zip',
      filters: [{ name: 'ZIP', extensions: ['zip'] }] });
    if (!target) return;
    send(context, { serial: '', save_to: target, saveOnly: true });
  }

  function songNote(level) {
    if (level.audio_included) return 'The audio comes with this level: its submitter declared the right to share it (' + (level.audio_licence || 'see the level’s page') + ').';
    if (level.source && level.source.url) return 'The song is not part of the level. It is fetched from the link below, or you add your own file.';
    return 'The song is not part of the level, and the level has no link to it yet: you add your own file.';
  }

  function levelDetail(level, review) {
    const counts = level.counts || {};
    const enemies = Object.entries(counts.enemies || {}).map(([name, count]) => name + ' ' + count).join(', ');
    const device = headset();
    const context = contextOf(level, review);
    const rated = review ? null : rating(level);
    const prefix = review ? review.name + '/' : '';
    const back = review ? button('← All submissions', () => { state.review = null; renderMaintainer(); })
      : button('← All levels', () => { state.level = null; renderLibrary(); });
    const link = level.source && level.source.url;
    return [
      h('div', { class: 'row' }, back),
      h('div', { class: 'detail' },
        image(level.cover && prefix + level.cover, 'cover', !!review),
        h('div', null,
          h('h2', null, (review ? 'REVIEW – ' : '') + level.title),
          h('p', { class: 'muted' }, View.songLine(level) + ' · ' + View.clock(level.duration_seconds)
            + (level.tempo_bpm ? ' · ' + level.tempo_bpm + ' BPM' : '') + ' · mapped by ' + (level.mapper || 'unknown')),
          h('p', null, level.description),
          h('p', null, tags(level)),
          rated ? h('p', { id: 'rating' }, h('span', { class: 'stars' }, View.ratingText(rated)), ' ',
            button('Rate this level', () => openUrl(rated.thread))) : null,
          h('div', { class: 'row' }, button(review ? 'Send to headset as a test' : 'Send to headset', () => send(context), 'action', busy() || !device || !!blockedReport()),
            button('Use my own file…', async () => { const picked = await pickFile(); if (picked) startSend(context, { audio: picked }); }, 'plain', busy() || !device || !!blockedReport()),
            button('Save as ZIP…', () => saveZip(context), 'plain', busy())),
          device ? h('p', { class: 'small muted' }, 'To ' + (device.model || device.serial) + '. The game is closed on the headset before copying. You can also drop a song file on this window.')
            : h('p', null, 'No headset is selected. ', button('Open the Device page', () => show('device'))))),
      ownershipBox(),
      sendPanel(context),
      state.linkError ? errorBox(state.linkError) : null,
      h('div', { class: 'frames' }, level.previews.map((path) => image(prefix + path, '', !!review))),
      h('h3', null, 'The song'),
      h('p', null, songNote(level)),
      link ? h('div', { class: 'row' }, h('span', { class: 'mono link' }, link), button('Open link', () => openUrl(link))) : null,
      h('h3', null, 'What it needs'),
      level.requires.length
        ? h('p', null, 'A game patched with the mod kit (Mod kit page): ' + level.requires.map(View.featureName).join(', ') + '.')
        : h('p', null, 'Nothing extra: it plays on the unmodified game.'),
      h('p', { class: 'small muted' }, View.sequencesNote(level)),
      h('h3', null, 'The workout'),
      h('p', null, View.workoutLine(level.workout) || 'Not measured for this level.'),
      h('p', { class: 'small muted' }, [(level.difficulties || []).join(', '), enemies && 'Targets: ' + enemies,
        counts.placed_triangles && counts.placed_triangles.toLocaleString() + ' scenery triangles', level.added && 'Added ' + level.added]
        .filter(Boolean).join(' · ')),
    ];
  }

  function card(level) {
    const rated = rating(level);
    return h('button', { class: 'card', onclick: () => openLevel(level), 'data-slug': level.slug },
      image(level.cover),
      h('div', { class: 'body' }, h('div', { class: 'title' }, level.title),
        h('div', { class: 'muted small' }, View.songLine(level) + ' · ' + View.clock(level.duration_seconds)),
        h('div', { class: 'small stars' }, rated && rated.count ? View.ratingText(rated) : ''),
        h('div', null, tags(level).slice(0, 3))));
  }

  // The grid draws only the rows near what is on screen, so a library of hundreds of levels stays light.
  function drawGrid() {
    const grid = document.getElementById('library-grid');
    if (!grid || !state.shown) return;
    const scroller = document.querySelector('main');
    const width = grid.clientWidth || 880;
    const columns = Math.max(1, Math.floor((width + 14) / CARD_WIDTH));
    const offset = ((scroller && scroller.scrollTop) || 0) - (grid.offsetTop || 0);
    const view = View.windowRows(offset, (scroller && scroller.clientHeight) || 800, ROW_HEIGHT, columns, state.shown.length);
    const key = [view.first, view.last, columns, state.shownKey].join(':');
    if (grid.dataset.window === key) return;
    grid.dataset.window = key;
    grid.style.paddingTop = view.padTop + 'px';
    grid.style.paddingBottom = view.padBottom + 'px';
    grid.style.gridTemplateColumns = 'repeat(' + columns + ', 1fr)';
    grid.replaceChildren(...state.shown.slice(view.first, view.last).map(card));
  }

  function setFilter(change) {
    Object.assign(state.filters, change);
    renderLibrary();
  }

  function select(id, label, value, options, onchange) {
    const node = h('select', { id, 'aria-label': label }, options.map(([key, text]) => h('option', { value: key, selected: key === value }, text)));
    node.value = value;
    node.addEventListener('change', () => onchange(node.value));
    return node;
  }

  const LENGTHS = [['', 'Any length', 0, 0], ['short', 'Under 2 minutes', 0, 120], ['medium', '2 to 4 minutes', 120, 240], ['long', 'Over 4 minutes', 240, 0]];

  function libraryControls(all) {
    const f = state.filters;
    const found = View.facets(all);
    const search = h('input', { type: 'text', id: 'library-search', placeholder: 'Search title, song, artist, mapper, tag', value: f.query, 'aria-label': 'Search levels', spellcheck: 'false' });
    search.addEventListener('input', () => {
      f.query = search.value;
      refreshGrid();
    });
    const length = (LENGTHS.find((item) => item[2] === f.minSeconds && item[3] === f.maxSeconds) || LENGTHS[0])[0];
    return h('div', { class: 'controls' }, search,
      h('div', { class: 'row' },
        select('library-sort', 'Sort by', state.sort, View.SORTS, (value) => { state.sort = value; renderLibrary(); }),
        select('filter-kit', 'Game', f.kit, [['all', 'Any game'], ['stock', 'Stock game'], ['kit', 'Needs mod kit']], (value) => setFilter({ kit: value })),
        select('filter-tag', 'World', f.tag, [['', 'Any world']].concat(found.tags.map((tag) => [tag, tag])), (value) => setFilter({ tag: value })),
        select('filter-difficulty', 'Difficulty', f.difficulty, [['', 'Any difficulty']].concat(found.difficulties.map((name) => [name, name])), (value) => setFilter({ difficulty: value })),
        select('filter-length', 'Length', length, LENGTHS.map((item) => [item[0], item[1]]), (value) => {
          const item = LENGTHS.find((entry) => entry[0] === value) || LENGTHS[0];
          setFilter({ minSeconds: item[2], maxSeconds: item[3] });
        }),
        select('filter-audio', 'Audio', f.audio, [['all', 'Any audio'], ['included', 'Audio included'], ['link', 'Fetched from link']], (value) => setFilter({ audio: value }))));
  }

  // Filter, sort and redraw the cards without rebuilding the controls (so typing in the search box keeps its place).
  function refreshGrid() {
    const all = state.library.levels;
    state.shown = View.sortLevels(View.filterLevels(all, state.filters), state.sort, state.library.ratings && state.library.ratings.levels);
    state.shownKey = (state.shownKey || 0) + 1;
    const count = document.getElementById('library-count');
    if (count) count.textContent = state.shown.length === all.length ? all.length + ' levels' : state.shown.length + ' of ' + all.length + ' levels';
    const none = document.getElementById('library-none');
    if (none) none.classList.toggle('hidden', state.shown.length > 0);
    drawGrid();
  }

  function renderLibrary() {
    const root = page('library');
    if (state.level) return root.replaceChildren(...levelDetail(state.level).filter(Boolean));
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
      parts.push(h('p', { class: 'lead' }, (state.library.title || 'Levels') + ' · ', h('span', { id: 'library-count' }, ''),
          state.library.how === 'offline' ? ' · shown from the copy kept on this computer (the library could not be reached)' : ''),
        libraryControls(state.library.levels),
        h('p', { class: 'muted hidden', id: 'library-none' }, 'No levels match. ',
          button('Clear filters', () => { state.filters = { kit: 'all', tag: '', difficulty: '', audio: 'all', minSeconds: 0, maxSeconds: 0, query: '' }; renderLibrary(); })),
        h('div', { class: 'grid virtual', id: 'library-grid' }));
    }
    root.replaceChildren(...parts);
    if (state.library && !state.libraryError) refreshGrid();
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
    // A game file the app does not know is what "Patch again" and "Restore original" repair, from the saved original;
    // any other reason (not the store's copy, not a Quest, another version) blocks them too.
    const report = blockedReport();
    const patchBlocked = !!report && report.checks.some((check) => check.state === 'fail' && check.id !== 'game_file');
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
      if (blockedReport()) parts.push(ownershipBox());
      if (!status.version_supported) {
        parts.push(h('div', { class: 'panel error' }, h('p', null, h('strong', null, 'This game version cannot be patched.')),
          h('p', null, 'The mod kit is made for Pistol Whip ' + status.supported_version + ' and refuses any other version. Stock-game levels still work.')));
      }
      parts.push(h('div', { class: 'row' },
        button(kind === 'patched' ? 'Patch again' : 'Patch my game', confirmPatch, 'action', busy() || !status.version_supported || !status.patcher_found || patchBlocked),
        button('Restore original', confirmRestore, 'plain', busy() || !status.version_supported || !status.backup_present || patchBlocked),
        button('Check again', loadModkit, 'plain', busy())),
        busy() && state.job.kind === 'install' ? h('p', null, 'A level is still being sent (Library page). Wait for it to finish, or cancel it there.') : null,
        h('p', { class: 'small muted' }, 'Each step is shown as it runs. If one fails or you cancel, run it again: finished steps are not repeated.'));
    }
    parts.push(jobPanel('patch'), jobPanel('restore'));
    root.replaceChildren(...parts.filter(Boolean));
  }

  // ---------------------------------------------------------------- Submit a level

  function emptyDraft() {
    return { level_zip: '', source_url: '', start_offset_hint: null, song_title: '', artist: '', mapper: '', description: '', tags: '',
      include_audio: false, licence: '', licence_note: '' };
  }

  async function chooseLevelZip() {
    const picked = await dialog.open({ multiple: false, title: 'Choose the built level', filters: [{ name: 'Level', extensions: ['zip'] }] });
    if (!picked) return;
    const form = state.submit;
    form.result = null;
    form.error = null;
    try {
      const found = await invoke('submit_describe', { level: picked });
      form.draft = Object.assign(emptyDraft(), form.draft || {}, { level_zip: picked, song_title: found.song_title, artist: found.artist,
        mapper: found.mapper, description: found.description });
      form.title = found.title;
      form.seconds = found.seconds;
    } catch (error) {
      form.error = error;
    }
    renderSubmit();
  }

  async function prepareSubmission() {
    const form = state.submit;
    form.working = true;
    form.note = 'Starting';
    form.result = null;
    form.error = null;
    renderSubmit();
    try {
      const draft = Object.assign({}, form.draft, { tags: View.splitTags(form.draft.tags),
        start_offset_hint: form.draft.start_offset_hint === '' || form.draft.start_offset_hint == null ? null : Number(form.draft.start_offset_hint) });
      form.result = await invoke('submit_prepare', { draft });
    } catch (error) {
      form.error = error;
    }
    form.working = false;
    renderSubmit();
  }

  function renderSubmit() {
    const root = page('submit');
    const form = state.submit;
    if (!form.draft) form.draft = emptyDraft();
    const draft = form.draft;
    const input = (key, label, help, attributes) => {
      const node = h(attributes && attributes.rows ? 'textarea' : 'input', Object.assign({ type: 'text', id: 'submit-' + key, spellcheck: 'false' }, attributes || {}));
      node.value = draft[key] == null ? '' : draft[key];
      node.addEventListener('input', () => { draft[key] = node.value; });
      return [h('label', { for: 'submit-' + key }, label), help ? h('p', { class: 'small muted' }, help) : null, node];
    };
    const include = h('input', { type: 'checkbox', id: 'submit-include', checked: !!draft.include_audio });
    include.addEventListener('change', () => { draft.include_audio = include.checked; renderSubmit(); });
    const licence = h('select', { id: 'submit-licence', 'aria-label': 'Why you may share the audio' },
      [h('option', { value: '' }, 'Choose a reason…')].concat((state.overview.licences || []).map((name) => h('option', { value: name, selected: draft.licence === name }, name))));
    licence.value = draft.licence;
    licence.addEventListener('change', () => { draft.licence = licence.value; });
    const result = form.result;
    const parts = [h('h2', null, 'Submit a level'),
      h('p', { class: 'lead' }, 'Offer a level you built to the public library. The app packs it without the song and without anything of the game’s, checks it, and makes one file. You then attach that file to a submission on the library’s page. The maintainer plays every submission on a headset before it is added.'),
      h('h3', null, '1. The level'),
      h('div', { class: 'row' }, button(draft.level_zip ? 'Choose another level…' : 'Choose the built level (.zip)…', chooseLevelZip, draft.level_zip ? 'plain' : 'action', form.working),
        h('span', { class: 'mono muted' }, draft.level_zip)),
      form.title ? h('p', null, h('strong', null, form.title), ' · ' + View.clock(form.seconds)) : null];
    if (draft.level_zip) {
      parts.push(h('h3', null, '2. About it'),
        ...input('source_url', 'Link to the recording', 'Where the exact recording you charted to can be found, normally its YouTube page. Players’ copies of the app fetch the song from it. Required.', { placeholder: 'https://' }),
        ...input('start_offset_hint', 'Seconds into that recording where your audio starts (optional)', 'Leave empty when your audio starts where the linked one does.', { type: 'number', step: '0.1' }),
        ...input('song_title', 'Song'), ...input('artist', 'Artist'), ...input('mapper', 'Mapper (you)'),
        ...input('description', 'Description', 'A sentence or two about the level.', { rows: '3' }),
        ...input('tags', 'World or theme tags', 'Short words, separated by commas. For example: neon, city, chase.'),
        h('h3', null, '3. The audio'),
        h('p', null, 'Levels are shared without their song. Include the audio only if it is yours to share.'),
        h('label', { class: 'inline', for: 'submit-include' }, include, ' Include the audio: I have the right to share it'),
        draft.include_audio ? h('div', { class: 'panel' }, h('label', { for: 'submit-licence' }, 'Why you may share it'), licence,
          ...input('licence_note', 'In your own words', 'For example: “I wrote and recorded this piece myself.” This is shown with the level.', { rows: '2' }),
          h('p', { class: 'small muted' }, 'The audio is stored at no more than 192 kbit/s. If the song is someone else’s and you have no permission, leave this off.')) : null,
        h('h3', null, '4. Check and make the file'),
        h('div', { class: 'row' }, button(form.working ? 'Working…' : 'Check the level and make the submission file', prepareSubmission, 'action', form.working)),
        form.working ? h('p', { 'aria-live': 'polite', id: 'submit-note' }, (form.note || 'Working') + '…') : null);
    }
    if (form.error) parts.push(errorBox(form.error));
    if (result && !result.ok) {
      parts.push(h('div', { class: 'panel error', role: 'alert', id: 'submit-problems' },
        h('p', null, h('strong', null, 'The level did not pass ' + result.problems.length + (result.problems.length === 1 ? ' check.' : ' checks.')), ' No file was made.'),
        h('ul', null, result.problems.map((problem) => {
          const plain = View.problemText(problem);
          return h('li', null, plain.text, h('div', { class: 'small muted' }, plain.detail));
        }))));
    }
    if (result && result.ok) {
      parts.push(h('div', { class: 'panel success', id: 'submit-done' },
        h('p', null, h('strong', null, 'It passed every check.'), ' The submission file is ready:'),
        h('p', { class: 'mono' }, result.file),
        h('ol', null, h('li', null, 'Open the submission page. The form is already filled in.'),
          h('li', null, 'Drag the file into the box at the bottom of the form.'),
          h('li', null, 'Tick the boxes and press “Submit new issue”. You need a free GitHub account.')),
        h('div', { class: 'row' }, button('Open submission page', () => openUrl(result.issue_url), 'action'),
          button('Show the file', () => invoke('reveal', { path: result.file }).catch((error) => { form.error = error; renderSubmit(); }))),
        h('p', { class: 'small muted' }, 'The app sends nothing itself and has no access to your GitHub account.')));
    }
    if (state.linkError) parts.push(errorBox(state.linkError));
    root.replaceChildren(...parts.filter(Boolean));
  }

  // ---------------------------------------------------------------- Maintainer (hidden unless switched on in Settings)

  async function loadMaintainer() {
    page('maintainer').replaceChildren(h('h2', null, 'Maintainer'), h('p', { class: 'lead' }, 'Reading the review folder…'));
    try {
      const items = await invoke('review_list');
      state.reviews = items.map((item) => Object.assign(item, { name: String(item.folder).split(/[\\/]/).filter(Boolean).pop() }));
      state.reviewError = null;
      if (state.review) state.review = state.reviews.find((item) => item.folder === state.review.folder) || null;
    } catch (error) {
      state.reviews = null;
      state.reviewError = error;
    }
    if (state.page === 'maintainer') renderMaintainer();
  }

  function renderMaintainer() {
    const root = page('maintainer');
    if (state.review) {
      const item = state.review;
      return root.replaceChildren(...levelDetail(item.level, item).filter(Boolean),
        h('h3', null, 'The submission'),
        h('p', null, 'Issue #' + item.issue + ' by ' + (item.author || 'unknown') + ', fetched ' + item.fetched + '. ',
          item.url ? button('Open the issue', () => openUrl(item.url)) : null),
        item.ok ? h('p', null, h('span', { class: 'status ok' }, 'Passed every check when it was fetched.'))
          : h('div', { class: 'panel error' }, h('p', null, h('strong', null, 'It did not pass the checks:')),
            h('ul', null, item.problems.map((problem) => h('li', null, View.problemText(problem).text, h('div', { class: 'small muted' }, problem.message))))),
        h('p', { class: 'small muted' }, 'On the headset it is listed as “REVIEW – ' + item.level.title + '”, so it cannot be mistaken for a library level. Accept or reject it with tools/review.py in the index repository.'));
    }
    const parts = [h('div', { class: 'row spread' }, h('h2', null, 'Maintainer'), button('Look again', loadMaintainer)),
      h('p', { class: 'lead' }, 'Submissions fetched with “python3 tools/review.py fetch N” in your clone of the index repository. Send one to your headset to play it before you accept it.')];
    if (state.reviewError) parts.push(errorBox(state.reviewError, h('div', { class: 'row' }, button('Open Settings', () => show('settings'), 'action'))));
    else if (state.reviews && !state.reviews.length) parts.push(h('p', { class: 'muted' }, 'No submissions in the review folder.'));
    else if (state.reviews) {
      parts.push(h('table', null, h('thead', null, h('tr', null, h('th', null, 'Submission'), h('th', null, 'From'), h('th', null, 'Checks'), h('th', null, ''))),
        h('tbody', null, state.reviews.map((item) => h('tr', null,
          h('td', null, h('div', null, h('strong', null, item.level.title)), h('div', { class: 'small muted' }, View.songLine(item.level) + ' · ' + View.clock(item.level.duration_seconds))),
          h('td', null, '#' + item.issue + ' · ' + (item.author || 'unknown')),
          h('td', null, h('span', { class: 'status ' + (item.ok ? 'ok' : 'bad') }, item.ok ? 'Passed' : item.problems.length + ' problems')),
          h('td', null, button('Open', () => { state.review = item; if (!busy()) state.job = null; renderMaintainer(); }, 'action')))))));
    }
    root.replaceChildren(...parts);
  }

  // ---------------------------------------------------------------- the welcome note and About

  // The author's note and its buttons. `onStart` is given on the welcome window only: it adds "Get started".
  function welcomeNote(onStart) {
    const about = state.overview || {};
    const hasTip = !!about.tip_url;
    return [
      ...View.welcomeParagraphs(Welcome, hasTip).map((text) => h('p', null, text)),
      h('p', { class: 'signoff' }, Welcome.signoff),
      Welcome.audience ? h('p', { class: 'small muted audience' }, Welcome.audience) : null,
      h('div', { class: 'row' },
        about.repository_url ? button(Welcome.buttons.star, () => openUrl(about.repository_url)) : null,
        hasTip ? button(Welcome.buttons.tip, () => openUrl(about.tip_url)) : null,
        onStart ? button(Welcome.buttons.start, onStart, 'action') : null),
    ];
  }

  // Shown once, on the very first launch on this computer. The backend decides and remembers; see core/src/welcome.rs.
  function showWelcome() {
    const root = document.getElementById('welcome');
    if (!root) return;
    const close = () => { root.classList.remove('open'); root.replaceChildren(); };
    root.classList.add('open');
    root.replaceChildren(h('div', { class: 'dialog note', role: 'dialog', 'aria-modal': 'true', 'aria-labelledby': 'welcome-title' },
      h('h2', { id: 'welcome-title' }, Welcome.title), ...welcomeNote(close)));
  }

  function renderAbout() {
    const about = state.overview || {};
    page('about').replaceChildren(
      h('h2', null, 'About Gunkata'),
      h('div', { class: 'panel note', id: 'about-note' }, ...welcomeNote(null)),
      h('p', null, 'Version ' + (about.version || '')),
      h('p', null, 'Gunkata is free and open source under the MIT licence. It includes third-party components under their own licences. ',
        about.licences_url ? button('Licences', () => openUrl(about.licences_url)) : null),
      h('p', { class: 'muted', id: 'about-notice' }, Welcome.notice),
      state.linkError ? errorBox(state.linkError) : null);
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
    const manual = h('input', { type: 'checkbox', id: 'setting-manual', checked: settings.song_choice === 'manual' });
    manual.addEventListener('change', () => { settings.song_choice = manual.checked ? 'manual' : ''; });
    const automatic = h('input', { type: 'checkbox', id: 'setting-auto-update', checked: settings.auto_update !== false });
    automatic.addEventListener('change', () => { settings.auto_update = automatic.checked; });
    const update = state.update || {};
    const updateNote = h('div', { id: 'update-note' });
    const checkNow = async () => {
      updateNote.replaceChildren(h('p', { 'aria-live': 'polite' }, 'Looking…'));
      try {
        state.update = await invoke('update_check');
        state.updateLater = '';
        renderBanner();
        renderSettings();
      } catch (error) {
        updateNote.replaceChildren(errorBox(error));
      }
    };
    const maintainer = h('input', { type: 'checkbox', id: 'setting-maintainer', checked: !!settings.maintainer });
    maintainer.addEventListener('change', () => { settings.maintainer = maintainer.checked; });
    const refresh = async () => {
      state.overview = await invoke('overview');
      showMaintainerTab();
    };
    const save = async () => {
      try {
        await invoke('save_settings', { settings });
        await refresh();
        state.library = null;
        state.images.clear();
        notice.replaceChildren(h('div', { class: 'panel success' }, h('p', null, h('strong', null, 'Saved.'))));
      } catch (error) {
        notice.replaceChildren(errorBox(error));
      }
    };
    const helper = state.overview.song_helper || {};
    const helperNote = h('div');
    const helperAction = async (action) => {
      helperNote.replaceChildren(h('p', { 'aria-live': 'polite' }, 'Working…'));
      try {
        if (action === 'clear') await invoke('clear_song_cache');
        else await invoke('song_helper', { action });
        if (action === 'install') { settings.song_choice = 'helper'; await invoke('save_settings', { settings }); }
        await refresh();
        renderSettings();
      } catch (error) {
        helperNote.replaceChildren(errorBox(error));
      }
    };
    root.replaceChildren(
      h('h2', null, 'Settings'),
      h('p', { class: 'lead' }, 'The app contacts the level library and, at start, the project’s page for a small settings file and for news of a new version. If you install the song helper, the app downloads it from the yt-dlp project, and the helper then contacts the links levels were built with. Nothing else is sent anywhere.'),
      ...field('index_source', 'Level library', 'A folder of packed levels on this computer, or the web address of an index.json. Empty: '
        + (state.overview.public_library ? 'the public library.' : 'the public library, once there is one (none yet).'), { directory: true, title: 'Choose the library folder' }),
      ...field('adb_path', 'adb', 'Leave empty to use the adb on this computer, or the copy inside the app.', { multiple: false, title: 'Choose the adb program' }),
      h('label', { for: 'setting-offset' }, 'Largest start difference (seconds)'),
      h('p', { class: 'small muted' }, 'If the music in your file starts earlier or later than in the charted recording by up to this much, the app trims or pads it. Beyond it the app asks you to look first.'),
      offset,
      h('label', { class: 'inline', for: 'setting-gun' }, gun, ' Mod kit: add the Boltgun as its own gun (experimental)'),
      h('p', { class: 'small muted' }, 'Off: the default pistol gets the boltgun look and sound. On: the default pistol stays as it is and a Boltgun is added to the gun case. The second way has not been played in a headset yet. Changing this takes effect the next time you patch.'),
      h('label', { class: 'inline', for: 'setting-manual' }, manual, ' Always add song files myself (don’t ask about the helper)'),
      h('label', { class: 'inline', for: 'setting-maintainer' }, maintainer, ' Show the Maintainer page'),
      ...field('review_dir', 'Review folder', 'For the Maintainer page: the “review” folder in your clone of the index repository.', { directory: true, title: 'Choose the review folder' }),
      h('p', null, ''),
      h('div', { class: 'row' }, button('Save', save, 'action')),
      notice,
      h('h3', null, 'Song helper'),
      h('div', { class: 'panel', id: 'helper-panel' },
        h('div', { class: 'row spread' }, h('strong', null, 'yt-dlp'),
          h('span', { class: 'status ' + (helper.found ? 'ok' : '') }, helper.found ? (helper.managed ? 'Installed by Gunkata' : 'Found on this computer') : 'Not installed')),
        helper.found ? h('p', { class: 'mono muted' }, helper.path + '  (' + helper.version + ')') : null,
        h('p', { class: 'small muted' }, 'A free program from the yt-dlp project, not part of Gunkata. With it, the app fetches each song from the link its level was built with. It is only installed when you ask. You are responsible for having the right to the audio you fetch.'),
        h('div', { class: 'row' },
          helper.found ? null : button('Install helper', () => helperAction('install'), 'action', helper.installable === false),
          helper.found && helper.managed ? button('Update helper', () => helperAction('update')) : null,
          helper.found && helper.managed ? button('Remove helper', () => helperAction('remove'), 'danger') : null),
        helper.found && !helper.managed ? h('p', { class: 'small muted' }, 'This copy was not installed by Gunkata: update or remove it the way you installed it.') : null,
        h('p', null, 'Fetched songs kept on this computer: ' + (state.overview.song_cache_files || 0) + ' (' + View.fileSize(state.overview.song_cache_bytes) + '). '),
        h('div', { class: 'row' }, button('Clear fetched songs', () => helperAction('clear'), 'plain', !state.overview.song_cache_files)),
        helperNote),
      h('h3', null, 'Updates'),
      h('div', { class: 'panel', id: 'update-panel' },
        h('div', { class: 'row spread' }, h('strong', null, 'Gunkata ' + state.overview.version),
          h('span', { class: 'status ' + (update.available ? 'warn' : update.last_check && !update.last_error ? 'ok' : '') },
            update.available ? 'Version ' + update.available.name + ' is available' : update.last_check && !update.last_error ? 'Up to date' : '')),
        h('label', { class: 'inline', for: 'setting-auto-update' }, automatic, ' Look for a new version when the app starts and once a day'),
        h('p', { class: 'small muted' }, 'Looking reads one small file from the project’s releases page. An update is downloaded only when you choose “Install and restart”, its signature is checked, and it is never installed while a level is being sent or the game is being patched. Press Save to keep this choice.'),
        update.supported === false ? h('p', { class: 'small muted' }, 'This is a development build: it does not update itself.') : null,
        h('p', { class: 'small muted', id: 'update-last' }, update.last_check ? 'Last looked: ' + new Date(update.last_check * 1000).toLocaleString() + '.' : 'Not looked yet.'),
        update.last_error ? h('p', { class: 'small', id: 'update-error' }, h('span', { class: 'status warn' }, 'The last look did not work: '), update.last_error) : null,
        h('div', { class: 'row' }, button('Check now', checkNow, 'plain', update.supported === false || (update.phase && update.phase !== 'idle')),
          update.available && update.phase === 'idle' ? button('Install and restart', installUpdate, 'action') : null),
        updateNote),
      h('h3', null, 'Where the app keeps its files'),
      h('p', { class: 'mono muted' }, state.overview.data_dir),
      h('p', { class: 'small muted' }, 'Settings, downloaded levels, built ZIPs, under sequences/ the enemy movements read from your own game, under song-cache/ the songs the helper fetched, under tools/ the helper, under submissions/ the files made by “Submit a level”, and under modkit/ the backup of your game file. Version ' + state.overview.version + '.'));
  }

  function showMaintainerTab() {
    const tab = document.getElementById('tab-maintainer');
    if (tab) tab.classList.toggle('hidden', !(state.overview && state.overview.settings.maintainer));
  }

  // ---------------------------------------------------------------- updates: one small banner, never a dialog

  async function installUpdate() {
    try {
      await invoke('update_install');
      state.update = await invoke('update_status');
    } catch (error) {
      // Quiet: the reason is on the Settings page.
    }
    renderBanner();
  }

  function renderBanner() {
    const root = document.getElementById('update-banner');
    if (!root) return;
    const update = state.update || {};
    const about = state.overview || {};
    const offer = update.available;
    const parts = [];
    if (about.motd) parts.push(h('p', { class: 'motd', id: 'motd' }, about.motd));
    if (about.update_required) parts.push(h('p', { id: 'update-required' }, 'This version of Gunkata is too old for the library’s online features. Install the update to get them back.'));
    if (offer && update.phase === 'downloading') {
      const percent = update.total ? Math.floor(100 * update.downloaded / update.total) + '%' : View.fileSize(update.downloaded || 0);
      parts.push(h('p', { id: 'update-progress' }, 'Downloading Gunkata ' + offer.name + '… ' + percent + '. You can keep using the app.'));
    } else if (offer && update.phase === 'waiting') {
      parts.push(h('p', { id: 'update-progress' }, 'Gunkata ' + offer.name + ' is ready. It will be installed as soon as the current transfer or patch has finished; nothing is interrupted.'));
    } else if (offer && update.phase === 'installing') {
      parts.push(h('p', { id: 'update-progress' }, 'Installing Gunkata ' + offer.name + '. The app will restart in a moment.'));
    } else if (offer && state.updateLater !== offer.version) {
      parts.push(h('div', { class: 'row spread', id: 'update-offer' },
        h('strong', null, 'Gunkata ' + offer.name + ' is available'),
        h('div', { class: 'row' },
          button('Install and restart', installUpdate, 'action'),
          button('Later', () => { state.updateLater = offer.version; state.updateNotes = false; renderBanner(); }),
          button('What’s new', () => { state.updateNotes = !state.updateNotes; renderBanner(); }))));
      if (state.updateNotes) parts.push(h('div', { class: 'notes', id: 'update-notes' }, offer.notes || 'No notes came with this version.'));
    }
    root.classList.toggle('hidden', parts.length === 0);
    root.replaceChildren(...parts);
  }

  // ---------------------------------------------------------------- start

  async function start() {
    for (const tab of document.querySelectorAll('.tab')) tab.addEventListener('click', () => show(tab.dataset.page));
    const scroller = document.querySelector('main');
    if (scroller) scroller.addEventListener('scroll', drawGrid);
    window.addEventListener('resize', drawGrid);
    tauri.event.listen('tauri://drag-drop', (event) => droppedFile(event.payload && event.payload.paths));
    tauri.event.listen('update', (event) => {
      state.update = event.payload;
      renderBanner();
      if (state.page === 'settings' && state.overview) renderSettings();
    });
    // The remote config was read and differs from the copy the app started with: addresses may have moved.
    tauri.event.listen('config', async () => {
      try { state.overview = await invoke('overview'); } catch (error) { return; }
      state.library = null;
      renderBanner();
      if (state.page === 'library') loadLibrary(true);
    });
    tauri.event.listen('note', (event) => {
      if (event.payload.kind === 'helper' && state.song) { state.song.note = event.payload.text; renderSongDialog(); }
      if (event.payload.kind === 'submit' && state.submit.working) { state.submit.note = event.payload.text; if (state.page === 'submit') renderSubmit(); }
    });
    try {
      state.overview = await invoke('overview');
      state.serial = state.overview.settings.serial || '';
    } catch (error) {
      page('device').replaceChildren(errorBox(error));
    }
    showMaintainerTab();
    invoke('update_status').then((found) => { state.update = found; renderBanner(); }).catch(() => {});
    renderBanner();
    if (state.overview && state.overview.welcome) showWelcome();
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
      else if (state.page === 'installed') loadInstalled();
      else if (state.page === 'library' || state.page === 'maintainer' || state.page === 'device') rerender();
    }).catch(() => {});
  }

  start();
})();
