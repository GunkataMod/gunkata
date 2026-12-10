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
    filters: { tag: '', difficulty: '', audio: 'all', minSeconds: 0, maxSeconds: 0, query: '', intensity: '', moves: '' },
    modkit: null,         // Gunkata on the game of the headset in use: the backend's `modkit_status`, or null while not known
    modkitError: null,
    pending: null,        // a send that waits for the setup step: { context, page }
    sort: 'newest',
    level: null,          // the library entry being looked at
    review: null,         // the submission being looked at on the Maintainer page: { issue, sub, folder, name, level }
    reviews: null,        // the open submissions on GitHub (core/src/intake.rs, Submission), or null before the first read
    reviewSession: null,  // what this session holds: the agreed GitHub account, the files played, the command awaiting its reply
    reviewWork: null,     // { issue, what: 'fetch' | 'gh' | 'post' | 'remove' | 'copy', error, note }
    reviewReplies: {},    // issue -> the library workflow's reply to a posted command
    reviewReasons: {},    // issue -> the reject reason being typed
    song: null,           // the song dialog, when it is open: { context, plan, failure, installing, note, error, never }
    job: null,            // the long operation in hand: { kind, title, steps, running, preparing, cancelling, result, error, note, context }
    modkitChecking: false,
    libraryLoading: null, // a token while the library is being read; "Cancel" there stops waiting
    make: { song: '', theme: '', copied: false },
    removing: '',         // the level being removed on the Installed page
    images: new Map(),
    submit: { draft: null, working: false, note: '', result: null, error: null },
    update: null,         // what the backend knows about updates: { phase, available, last_error, ... }
    updateLater: '',      // the version the user said "Later" to; the banner stays away until a newer one or the next start
    updateNotes: false,   // "What's new" is open
    steam: null,          // Pistol Whip on Steam on this PC: the backend's `steam_status`, or null while not known (Windows only)
    steamError: null,
    steamChecking: false,
    steamDetails: false,  // the Setup page shows the folders (opened by the person)
    switching: false,     // the person asked to choose again between the Quest and Steam
    installedLevels: null, // the levels on the game in use, for the Library's "Installed" and "Update available": { place, levels }
    // My levels: the levels the person built, as the backend's `my_levels` lists them (null before the first read),
    // the files it could not take, and what this page has to say.
    mine: { levels: null, rejected: [], error: null, loading: false, last: 0, news: false, announce: [], adding: false, added: null, addError: null,
      removing: '', orphans: null, notice: null, restored: '', restoring: '' },
  };
  // The library's wall of posters, in pixels (style.css: .grid.virtual): the narrowest a card may be, the gap
  // between cards, and the lines under each poster. A card's poster is 9:16 at the card's width.
  const CARD_WIDTH = 168;
  const CARD_GAP = 16;
  const CARD_BODY = 114;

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

  // Put `nodes` in place of what `root` holds, skipping null and false as h() does. The DOM's own
  // replaceChildren writes the word "null" for a null child, which is how "nullnullnull" once appeared
  // under a finished job's progress bar.
  function setChildren(root, ...nodes) {
    root.replaceChildren(...nodes.flat().filter((node) => node != null && node !== false));
  }

  const button = (label, onclick, kind, disabled) => h('button', { class: kind || 'plain', onclick, disabled: !!disabled }, label);

  function errorBox(error, extra) {
    const known = error && typeof error === 'object' && error.message;
    // A headset that did not pass the ownership check: the one plain sentence, the reason smaller, and a way to look again.
    const blocked = known && error.code === 'ownership';
    return h('div', { class: 'panel error', role: 'alert' },
      h('p', null, h('strong', null, known ? error.message : 'Something went wrong: ' + String(error))),
      known && error.hint ? h('p', blocked ? { class: 'reason' } : null, error.hint) : null,
      blocked ? h('div', { class: 'row' }, button(state.looking ? 'Checking…' : 'Re-check', recheck, 'plain', state.looking)) : null, extra || null);
  }

  // The ownership check of the headset in use, when it did not pass: installs and patches are blocked.
  function blockedReport() {
    const device = headset();
    return device && device.ownership && !device.ownership.ok ? device.ownership : null;
  }

  // A Steam copy the app cannot work with: the one plain sentence and what to do (the Setup page says the rest).
  function steamBlock() {
    const steam = state.steam;
    if (!steam || !steam.found || !View.STEAM_REFUSED.includes(steam.state)) return null;
    return h('div', { id: 'steam-block' }, errorBox({ code: steam.state, message: steam.message, hint: steam.hint },
      h('div', { class: 'row' }, button('Open Setup', () => go('setup'), 'action'))));
  }

  function ownershipBox() {
    const report = blockedReport();
    if (!report) return null;
    // Only the game file is in question, and the Setup page is where one press puts it right.
    const fileOnly = (report.checks || []).every((check) => check.state !== 'fail' || check.id === 'game_file');
    return h('div', { id: 'ownership-block' }, errorBox({ code: 'ownership', message: report.message, hint: report.reason },
      fileOnly && state.page !== 'setup' ? h('div', { class: 'row' }, button('Open Setup', () => go('setup'), 'action')) : null));
  }

  // "Re-check": ask the headset again. A refusal that no longer applies is cleared.
  async function recheck() {
    if (state.looking) return undefined;
    state.looking = true;
    rerender();
    try {
      state.devices = await invoke('devices');
      state.serial = View.pickHeadset(state.devices.devices, state.serial);
      state.deviceError = null;
    } catch (error) {
      state.deviceError = error;
    }
    state.looking = false;
    if (state.job && !state.job.running && state.job.error && state.job.error.code === 'ownership' && !blockedReport()) state.job = null;
    updateChip();
    return loadModkit();
  }

  function toolLine(status) {
    return h('div', { class: 'panel' },
      h('div', { class: 'row spread' }, h('strong', null, status.name),
        h('span', { class: 'status ' + (status.found ? 'ok' : 'bad') }, status.found ? 'Found' : 'Not found')),
      status.found ? h('p', { class: 'mono' }, status.path + '  (' + status.version + ')') : h('p', null, status.problem),
      status.help.length ? h('ol', null, status.help.map((step) => h('li', null, step))) : null);
  }

  // `path` may be a list: the first that can be read is shown (a level's larger poster, then its game cover).
  function image(path, className, review, alt) {
    const paths = (Array.isArray(path) ? path : [path]).filter(Boolean);
    const node = h('img', { class: className || '', alt: alt || '', decoding: 'async' });
    if (!paths.length) return h('div', { class: 'nocover ' + (className || '') });
    const load = (index) => {
      const key = (review ? 'review:' : '') + paths[index];
      if (state.images.has(key)) { node.src = state.images.get(key); return; }
      invoke('library_image', { path: paths[index], review: !!review }).then((url) => { state.images.set(key, url); node.src = url; })
        .catch(() => { if (index + 1 < paths.length) load(index + 1); });
    };
    load(0);
    return node;
  }

  // A level's poster: the larger picture a shared level may carry, else the 180 x 320 cover the game shows.
  // Shown whole at 9:16 in a box of that shape; an older cover of another shape sits inside it, not cropped.
  function poster(level, prefix, review, className, alt) {
    const inside = (name) => name && (prefix || '') + name;
    const picture = image([inside(level.poster), inside(level.cover)], '', review, alt);
    return h('div', { class: 'poster ' + (className || '') + (level.poster || level.cover ? '' : ' empty') },
      level.poster || level.cover ? picture : h('span', { class: 'poster-title', 'aria-hidden': 'true' }, level.title || ''));
  }

  function openUrl(url) {
    return invoke('open_url', { url }).catch((error) => { state.linkError = error; rerender(); });
  }

  function page(name) {
    return document.getElementById('page-' + name);
  }

  // The pages by the names their tabs carry, for "Back to …".
  const PAGE_NAMES = { setup: 'Setup', device: 'Device', library: 'Library', mine: 'My levels', installed: 'Installed', make: 'Make a level',
    submit: 'Submit a level', maintainer: 'Maintainer', settings: 'Settings', about: 'About Gunkata' };

  // `from` is the page a button on another page led here from: the page then offers "Back to" it. A tab, or
  // the app moving by itself (a job's page, the setup guide), leaves no way back to offer; drawing the same
  // page again keeps the one it has.
  function show(name, from) {
    state.backTo = from && from !== name ? from : name === state.page ? state.backTo : null;
    state.page = name;
    for (const tab of document.querySelectorAll('.tab')) tab.classList.toggle('current', tab.dataset.page === name);
    for (const section of document.querySelectorAll('.page')) section.classList.toggle('current', section.id === 'page-' + name);
    ({ setup: loadSetup, device: loadDevices, library: loadLibrary, mine: openMine, installed: loadInstalled, settings: renderSettings,
      make: renderMake, submit: renderSubmit, maintainer: loadMaintainer, about: renderAbout })[name]();
    renderBack();
    renderActivity();
  }

  // A button on one page that opens another: the other page gets "Back to" this one, which returns to it as it
  // was (what was typed or chosen there is kept in `state`, so nothing is lost either way). Focus goes to the
  // back button, the first thing on the new page, so a keyboard or a screen reader starts there.
  function go(name) {
    show(name, state.page);
    const back = document.getElementById('back-button');
    if (back && back.focus) back.focus();
  }

  function goBack() {
    const to = state.backTo;
    if (!to) return;
    show(to);
    const heading = page(to) && page(to).querySelector('h2');
    if (heading && heading.focus) {
      heading.setAttribute('tabindex', '-1');
      heading.focus();
    }
  }

  function renderBack() {
    const bar = document.getElementById('page-back');
    if (!bar) return;
    const to = state.backTo;
    bar.classList.toggle('hidden', !to);
    setChildren(bar, to ? h('button', { class: 'plain', id: 'back-button', onclick: goBack, 'aria-label': 'Back to ' + PAGE_NAMES[to] },
      '← Back to ' + PAGE_NAMES[to]) : null);
  }

  function headset() {
    return state.devices && state.devices.devices.find((device) => device.serial === state.serial);
  }

  // ---------------------------------------------------------------- where you play: a Quest, or Steam on this PC

  const steamOffered = () => !!(state.overview && state.overview.steam_supported);
  const questFound = () => { const device = headset(); return !!(device && device.game && device.game.installed); };
  const steamFound = () => !!(state.steam && state.steam.found);

  // "quest", "steam", or "" while the person has not chosen and the app finds both or neither.
  function target() {
    return View.chooseTarget(steamOffered(), state.overview ? state.overview.settings.target : '', questFound(), steamFound());
  }

  const onSteam = () => target() === 'steam';

  async function chooseTarget(choice) {
    state.overview.settings.target = choice;
    state.switching = false;
    state.job = state.job && state.job.running ? state.job : null;
    try { await invoke('save_settings', { settings: state.overview.settings }); } catch (error) { /* asked again next start */ }
    updateChip();
    if (choice === 'steam') await loadSteam(); else if (state.serial) await loadModkit();
    loadInstalledVersions();
    rerender();
  }

  // What the app knows about Gunkata on the game in use, in the shape a level compares itself with.
  function gameStatus() {
    return onSteam() ? View.steamGate(state.steam) : state.modkit;
  }

  // The game is there and may be used: a headset that passed the check, or a Steam copy Gunkata works with.
  function gameThere() {
    if (onSteam()) return steamFound() && !View.STEAM_REFUSED.includes(state.steam.state);
    return !!headset() && !blockedReport();
  }

  function loadGame() {
    return onSteam() ? loadSteam() : loadModkit();
  }

  async function loadSteam() {
    if (!steamOffered()) return undefined;
    state.steamChecking = true;
    rerender();
    try {
      state.steam = await invoke('steam_status');
      state.steamError = null;
    } catch (error) {
      state.steamError = error;
    }
    state.steamChecking = false;
    updateChip();
    return rerender();
  }

  async function chooseSteamFolder() {
    const picked = await dialog.open({ directory: true, multiple: false, title: 'Choose the Pistol Whip folder (in Steam: Manage, Browse local files)' });
    if (!picked) return undefined;
    try {
      state.steam = await invoke('steam_choose', { folder: picked });
      state.steamError = null;
      state.overview.settings.steam_game_dir = state.steam.game_dir || picked;
    } catch (error) {
      state.steamError = error;
    }
    updateChip();
    return rerender();
  }

  // Gunkata's files copied in by hand (no backup of the originals): only Steam can put the originals back.
  function verifyButton() {
    return h('div', { class: 'row', id: 'steam-verify' }, button('Let Steam verify the game files', () => invoke('steam_validate').then(() => {
      state.steamVerifyAsked = true; rerender();
    }).catch((error) => { state.linkError = error; rerender(); }), 'action', busy()),
    state.steamVerifyAsked ? h('span', { class: 'small muted' }, 'Steam is checking the game. When it has finished, press “Check again”.') : null);
  }

  function startPistolWhip() {
    return invoke('steam_launch').catch((error) => { state.linkError = error; rerender(); });
  }

  // The two cards: shown when the app finds both (or neither), and when the person asks to change.
  function targetCards() {
    if (!steamOffered()) return null;
    const chosen = target();
    if (chosen && !state.switching) {
      return h('p', { class: 'small muted', id: 'target-line' }, 'Where you play: ' + (chosen === 'steam' ? 'Steam on this PC' : 'Quest headset') + '. ',
        button('Change', () => { state.switching = true; rerender(); }, 'plain', busy()));
    }
    const device = headset();
    const card = (id, title, line, found) => h('button', { class: 'target-card' + (chosen === id ? ' current' : ''), id: 'target-' + id, onclick: () => chooseTarget(id), disabled: busy() },
      h('strong', null, title), h('span', { class: 'small ' + (found ? 'status ok' : 'muted') }, line));
    return h('div', { id: 'target-choice' },
      h('p', null, h('strong', null, 'Where do you play Pistol Whip?')),
      h('div', { class: 'target-cards' },
        card('quest', 'Quest headset', device ? 'Connected: ' + (device.model || device.serial) : 'Plug it in with a USB cable', questFound()),
        card('steam', 'Steam on this PC', steamFound() ? 'Found in your Steam library' : state.steam ? 'Not found yet' : 'Looking…', steamFound())),
      h('p', { class: 'small muted' }, 'You can change this at any time on this page. Nothing is uploaded either way: the app works on your own copy of the game.'),
      // Opened with "Change": a way back that changes nothing.
      chosen && state.switching ? h('div', { class: 'row' }, button('Keep ' + (chosen === 'steam' ? 'Steam on this PC' : 'the Quest headset'),
        () => { state.switching = false; rerender(); }, 'plain', busy())) : null);
  }

  function updateChip() {
    const chip = document.getElementById('headset-chip');
    if (onSteam()) {
      const steam = state.steam;
      chip.textContent = steam && steam.found ? 'Steam · Pistol Whip ' + (steam.game_version || '') : 'Steam: Pistol Whip not found';
      chip.classList.toggle('ok', steamFound());
      return;
    }
    const device = headset();
    chip.textContent = device ? (device.model || device.serial) + (device.game && device.game.installed ? ' · Pistol Whip ' + device.game.version : '') : 'No headset';
    chip.classList.toggle('ok', !!device);
  }

  // ---------------------------------------------------------------- jobs (long operations)
  //
  // Everything that takes longer than a moment is one job. A click makes it at once (`begin`), before anything is
  // asked of the backend, so the button that started it is disabled and its progress is on screen within the same
  // frame. While a job is in hand nothing else starts, and a Cancel button is on screen: in the job's own panel
  // on the page it belongs to, or on the strip at the top of every other page.

  const busy = () => !!(state.job && state.job.running);

  // Take the app for a job. Null when one is already in hand: a second click starts nothing.
  function begin(kind, context, extra) {
    if (busy()) return null;
    const saveOnly = !!(extra && extra.saveOnly);
    const steam = onSteam() && !saveOnly;
    state.job = Object.assign({ kind, title: View.jobTitle(kind, context, saveOnly, steam), steps: View.plannedSteps(kind, saveOnly, steam), running: true, steam,
      preparing: true, starting: false, cancelling: false, cancelled: false, result: null, error: null, note: '', errorActions: null,
      context: context || null }, extra || {});
    rerender();
    return state.job;
  }

  // The job is still the one in hand and was not cancelled: an await may go on with it.
  const current = (job) => !!job && state.job === job && !job.cancelled;

  // A job that ends without the backend: it failed while getting ready, or was cancelled before anything started.
  function endJob(job, change) {
    if (state.job !== job) return;
    Object.assign(job, { running: false, preparing: false, starting: false, cancelling: false }, change || {});
    rerender();
  }

  // A job that turned out not to be needed (the song dialog asks first, the file picker was closed).
  function dropJob(job) {
    if (state.job === job) state.job = null;
    rerender();
  }

  // Hand the job to the backend. `job` is the one `begin` made at the click; without it, one is made here.
  async function startJob(kind, args, job) {
    job = job || begin(kind, args && args.context);
    if (!job) return null;
    job.starting = true;
    try {
      // A send, a setup, a restore or a rebuild goes to the game in use: the headset, or Steam on this PC.
      const steam = job.steam && ['install', 'install_mine', 'patch', 'restore', 'packs_sync'].includes(kind);
      const labels = await invoke('start_job', { kind, serial: (args && args.saveOnly) || steam ? '' : state.serial, request: (args && args.request) || null,
        draft: (args && args.draft) || null, target: steam ? 'steam' : null });
      job.starting = false;
      job.preparing = false;
      job.steps = labels.map((label) => ({ label, state: '', detail: '', fraction: null }));
      // Cancel was pressed while the backend was being asked: pass it on now.
      if (job.cancelled) invoke('cancel_job');
    } catch (error) {
      // The backend is busy with something this window lost track of: show that, with its Cancel.
      if (error && error.code === 'busy') return adoptRunning();
      endJob(job, { error });
      return null;
    }
    rerender();
    return job;
  }

  // Draw whatever the backend is running, when this window does not know about it (it was reloaded).
  async function adoptRunning() {
    try {
      const view = await invoke('job_status');
      if (view && view.running) {
        state.job = { kind: view.kind, title: View.jobTitle(view.kind), steps: view.steps.map((step) => Object.assign({}, step)), running: true, preparing: false,
          starting: false, cancelling: false, cancelled: false, result: null, error: null, note: '', errorActions: null, context: null };
      }
    } catch (error) { /* an older backend: nothing to adopt */ }
    rerender();
    return null;
  }

  function cancelJob() {
    const job = state.job;
    if (!job || !job.running || job.cancelling) return;
    job.cancelled = true;
    job.cancelling = true;
    // Nothing has reached the backend yet: there is nothing to stop, and nothing was started.
    if (job.preparing && !job.starting) return endJob(job, { note: 'Cancelled. Nothing was started.' });
    if (!job.preparing) invoke('cancel_job');
    rerender();
  }

  function dismissJob() {
    if (state.job && !state.job.running) state.job = null;
    rerender();
  }

  // The bar, the stage in words and Cancel: the part every job's panel and the strip share.
  function progressParts(job, ids) {
    const progress = View.sendProgress(job.steps);
    const fill = h('div', { class: 'fill ' + progress.state + (job.running && !progress.determinate ? ' working' : '') });
    fill.style.width = (job.running && !job.steps.length ? 8 : progress.percent) + '%';
    const stage = job.cancelling ? 'Stopping' : job.steps.length ? progress.label : 'Starting';
    return [
      job.running || job.result ? h('div', { class: 'bar', role: 'progressbar', 'aria-valuenow': String(progress.percent), 'aria-valuemin': '0', 'aria-valuemax': '100',
        'aria-busy': job.running && !progress.determinate ? 'true' : 'false' }, fill) : null,
      job.running ? h('p', { id: ids.stage }, stage + '…', progress.detail && !job.cancelling ? h('span', { class: 'muted small' }, ' ' + progress.detail) : null) : null,
      job.running ? h('div', { class: 'row' },
        button(job.cancelling ? 'Stopping…' : 'Cancel', cancelJob, 'plain', job.cancelling),
        h('span', { class: 'muted small' }, job.cancelling ? 'It stops as soon as the step in hand allows.'
          : job.steam && (job.kind === 'patch' || job.kind === 'restore' || job.kind === 'packs_sync') ? 'Cancelling stops it; pressing the button again carries on from where it stopped.'
          : job.kind === 'patch' || job.kind === 'restore' || job.kind === 'packs_sync' ? 'Cancelling stops before the next step. A copy of the game file to the headset that has started is finished first.'
          : 'Cancelling stops it and removes anything half-made.')) : null];
  }

  // What a finished job leaves on screen: its result, a plain note (cancelled), or its error with what can be done.
  // After Gunkata is set up on Steam, and after the first level installed there: the game's mod.io screen, in plain
  // words, and the button that starts the game through Steam. The app never starts it by itself.
  function steamAfter(job) {
    if (!job || !job.steam || !job.result) return null;
    const note = job.kind === 'patch' ? (state.steam && state.steam.modio_note) || '' : job.result.note || '';
    return h('div', { id: 'steam-after' },
      note ? h('div', { class: 'panel', id: 'modio-note' }, h('p', null, h('strong', null, 'Before you play: the game asks about mod.io')), h('p', null, note)) : null,
      h('div', { class: 'row' }, button('Start Pistol Whip', startPistolWhip, 'action'),
        h('span', { class: 'small muted' }, 'Opens Steam, which starts the game. Levels are under Remixes > Local.')));
  }

  function outcomeParts(job) {
    return [
      job.result && job.result.message ? h('div', { class: 'panel success' }, h('p', null, h('strong', null, job.result.message)),
        job.result.audio && job.result.audio.sha256 ? h('p', { class: 'small muted' }, 'sha256 ' + job.result.audio.sha256) : null,
        (job.result.needs_pack || []).length ? h('div', { class: 'row', id: 'needs-pack-after' }, button('Open the Installed page', () => go('installed'), 'action')) : null) : null,
      job.note ? h('p', { class: 'muted', id: 'job-note' }, job.note) : null,
      job.error ? errorBox(job.error, job.errorActions ? job.errorActions(job.error) : null) : null,
      steamAfter(job)];
  }

  function stepList(job) {
    return h('ol', { class: 'steps' }, job.steps.map((step) => h('li', { class: step.state },
      h('div', null, step.label + (step.state === 'skipped' ? ' (already done)' : '')),
      step.detail ? h('div', { class: 'detail-line' }, step.detail) : null)));
  }

  function jobPanel(kind) {
    const job = state.job;
    const kinds = Array.isArray(kind) ? kind : [kind];
    if (!job || !kinds.includes(job.kind)) return null;
    return h('div', { class: 'panel', 'aria-live': 'polite', id: 'job-panel' },
      job.steps.length ? stepList(job) : null, ...progressParts(job, { stage: 'job-stage' }), ...outcomeParts(job));
  }

  // The page a job's own panel is on, and whether that page is the one in view.
  function jobPage(job) {
    if (job.kind === 'install') return job.context && job.context.review ? 'maintainer' : 'library';
    if (job.kind === 'packs_sync') return state.page === 'installed' || state.page === 'mine' ? state.page : 'settings';
    if (job.kind === 'install_mine') return 'mine';
    return { patch: 'setup', restore: 'settings', helper_install: 'settings', helper_update: 'settings', submit: 'submit' }[job.kind] || 'library';
  }

  function sameContext(a, b) {
    return !!a && !!b && a.slug === b.slug && (a.review || null) === (b.review || null);
  }

  function panelOnPage(job) {
    if (state.song && (job.kind === 'helper_install' || job.kind === 'helper_update')) return true;      // the song dialog shows it
    if (state.page !== jobPage(job)) return false;
    if (job.kind !== 'install') return true;
    if (!job.context) return false;
    return state.page === 'library' ? !!state.level && sameContext(job.context, contextOf(state.level))
      : !!state.review && !!state.review.level && sameContext(job.context, contextOf(state.review.level, state.review));
  }

  function showJob() {
    const job = state.job;
    if (!job) return;
    if (job.kind === 'install' && job.context) {
      if (job.context.review) state.review = reviewByFolder(job.context.review) || state.review;
      else state.level = job.context.level;
    }
    show(jobPage(job));
  }

  // The strip at the top of every page: what is running, how far it is, and Cancel. It is drawn whenever the
  // job's own panel is not in view, so there is never a job on its way without a visible way to stop it.
  function renderActivity() {
    const root = document.getElementById('activity');
    if (!root) return;
    const job = state.job;
    const live = !!job && (job.running || job.result || job.error || job.note);
    if (!live || panelOnPage(job)) {
      root.classList.add('hidden');
      return root.replaceChildren();
    }
    root.classList.remove('hidden');
    const known = job.error && typeof job.error === 'object' && job.error.message;
    const reachable = job.kind !== 'install' || !!job.context;
    setChildren(root, 
      h('div', { class: 'row spread' }, h('strong', { id: 'activity-title' }, job.title),
        h('div', { class: 'row' }, reachable ? button('Show', showJob) : null, job.running ? null : button('Dismiss', dismissJob))),
      ...progressParts(job, { stage: 'activity-stage' }),
      job.result && job.result.message ? h('p', { id: 'activity-result' }, job.result.message) : null,
      job.note ? h('p', { class: 'muted' }, job.note) : null,
      job.error ? h('p', { id: 'activity-error' }, h('span', { class: 'status bad' }, known ? job.error.message : 'Something went wrong: ' + String(job.error)),
        known && job.error.hint ? ' ' + job.error.hint : '') : null);
  }

  tauri.event.listen('job-progress', (event) => {
    if (!state.job || state.job.kind !== event.payload.kind || state.job.preparing) return;
    View.applyProgress(state.job.steps, event.payload);
    rerender();
  });

  tauri.event.listen('job-finished', async (event) => {
    const job = state.job;
    if (!job || job.kind !== event.payload.kind) return undefined;
    job.running = false;
    job.cancelling = false;
    job.preparing = false;
    job.result = event.payload.ok ? event.payload.result : null;
    job.error = event.payload.error || null;
    // Cancelling is not a failure: say what happened in a plain line.
    if (job.error && job.error.code === 'cancelled') {
      job.note = 'Cancelled. ' + (job.kind === 'patch' || job.kind === 'restore' ? 'Press the button again whenever you like: finished steps are not repeated.' : 'Nothing half-made was kept.');
      job.error = null;
    }
    if (job.error && job.onFail) job.onFail(job.error);
    if (job.result && job.onDone) await job.onDone(job.result);
    if (state.job !== job) return undefined;       // what followed it has taken over (the send after the helper)
    if (job.kind === 'patch' || job.kind === 'restore') return job.steam ? loadSteam() : loadModkit();
    if (job.kind === 'packs_sync') { if (job.steam) loadSteam(); if (state.page === 'installed') loadInstalled(); if (state.page === 'mine') loadInstalledVersions(true); return rerender(); }
    // A level of one's own: what is on the game, and the app's record of which build went there, changed.
    if (job.kind === 'install_mine') {
      if (job.result) { loadInstalledVersions(true); loadMine('after'); }
      if (job.result && job.options && job.options.allow_rebuild) { if (job.steam) loadSteam(); else { state.modkit = null; loadModkit(); } }
      if (job.error && ['needs_setup', 'needs_kit_update'].includes(job.error.code)) { if (job.steam) loadSteam(); else { state.modkit = null; loadModkit(); } }
      return rerender();
    }
    // A send that rebuilt the game file changed what the game has.
    if (job.kind === 'install' && job.result && job.steps.length === 9) { if (job.steam) loadSteam(); else { state.modkit = null; loadModkit(); } }
    if (job.kind !== 'install') return rerender();
    // What is on the game changed: the Library's "Installed" and "Update available" follow.
    if (job.result && !job.saveOnly) loadInstalledVersions(true);
    if (job.context && job.context.review && job.result) refreshReviewSession();
    // The game is not what the app thought (reinstalled, updated, restored by Steam): look again.
    if (job.error && ['needs_setup', 'needs_kit_update'].includes(job.error.code)) { if (job.steam) loadSteam(); else { state.modkit = null; loadModkit(); } }
    // A send that failed over its song goes back to the one dialog, with the reason at its top.
    const failure = View.songFailure(job.error);
    if (failure && job.context) return openSongDialog(job.context, failure);
    return rerender();
  });

  function rerender() {
    ({ setup: renderSetup, device: renderDevices, library: renderLibrary, mine: renderMine, installed: () => {}, settings: () => { renderGamePanel(); renderPacksPanel(); renderHelperPanel(); },
      make: () => {}, submit: renderSubmit, maintainer: renderMaintainer, about: () => {} })[state.page]();
    renderSongDialog();
    renderActivity();
  }

  // ---------------------------------------------------------------- Device

  async function loadDevices() {
    setChildren(page('device'), h('h2', null, 'Device'), h('p', { class: 'lead' }, 'Looking for your headset…'));
    if (steamOffered()) invoke('steam_status').then((found) => { state.steam = found; if (state.page === 'device') renderDevices(); updateChip(); }).catch((error) => { state.steamError = error; });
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
          game.version === state.devices.supported_modkit_version ? '' : ' · Gunkata is made for ' + state.devices.supported_modkit_version + ' and cannot be set up on this version');
    return h('div', { class: 'panel' },
      h('div', { class: 'row spread' },
        h('strong', null, (device.model || 'Android device') + (device.is_quest ? '' : ' (not a Quest)')),
        device.usable
          ? (device.serial === state.serial && !onSteam() ? h('span', { class: 'status ok' }, 'In use')
            : button('Use this headset', () => {
              state.serial = device.serial;
              if (state.overview && steamOffered()) state.overview.settings.target = 'quest';
              state.modkit = null;
              loadModkit();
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
        ? errorBox({ code: 'ownership', message: device.ownership.message, hint: device.ownership.reason },
          (device.ownership.checks || []).every((check) => check.state !== 'fail' || check.id === 'game_file') ? h('div', { class: 'row' }, button('Open Setup', () => go('setup'), 'action')) : null) : null);
  }

  function renderDevices() {
    const root = page('device');
    const data = state.devices;
    const parts = [h('h2', null, 'Device'),
      h('p', { class: 'lead' }, 'The app talks to your headset over USB with adb, Google’s Android tool. A copy comes with the app; if this computer already has adb, that one is used.')];
    if (state.deviceError) parts.push(errorBox(state.deviceError));
    if (steamOffered()) {
      const steam = state.steam;
      parts.push(h('h3', null, 'Steam on this PC'), h('div', { class: 'panel', id: 'device-steam' },
        h('div', { class: 'row spread' }, h('strong', null, 'Pistol Whip on Steam'),
          h('span', { class: 'status ' + (steamFound() ? 'ok' : '') }, !steam ? 'Looking…' : steam.found ? steam.title : 'Not found')),
        steam && !steam.found ? h('p', { class: 'small muted' }, steam.hint) : null,
        h('div', { class: 'row' }, onSteam() ? h('span', { class: 'status ok' }, 'In use') : button('Use Steam on this PC', () => chooseTarget('steam'), 'plain', busy() || !steamFound()),
          button('Open Setup', () => go('setup'))),
        steamDetails()));
    }
    if (data) {
      parts.push(h('h3', null, steamOffered() ? 'Quest headset' : 'adb'), toolLine(data.adb),
        data.adb.found ? h('p', { class: 'small muted' }, data.adb.bundled ? 'This is the copy that came with the app.' : 'This is the adb already installed on this computer.') : null,
        h('div', { class: 'row' }, button('Look again', loadDevices, 'action'), button('Choose adb…', chooseAdb), button('Show the setup guide', () => go('setup'))));
      if (data.adb.found) {
        parts.push(h('h3', null, 'Connected'));
        if (data.devices.length) parts.push(...data.devices.map(deviceRow));
        else parts.push(h('div', { class: 'panel' }, h('p', null, h('strong', null, 'No headset is connected.')),
          h('ol', null, data.help.map((step) => h('li', null, step)))));
      }
    }
    setChildren(root, ...parts);
  }

  // ---------------------------------------------------------------- Setup (first run, and whenever the game needs Gunkata again)

  async function loadSetup() {
    // "Look again" says it is looking from the click on, and cannot be pressed twice.
    state.looking = true;
    renderSetup();
    // On Windows the Steam copy is looked for at the same time as the headset.
    const steam = steamOffered() ? invoke('steam_status').then((found) => { state.steam = found; state.steamError = null; })
      .catch((error) => { state.steamError = error; }) : Promise.resolve();
    try {
      state.devices = await invoke('devices');
      state.serial = View.pickHeadset(state.devices.devices, state.serial);
      state.deviceError = null;
    } catch (error) {
      state.deviceError = error;
    }
    await steam;
    state.looking = false;
    updateChip();
    if (state.page === 'setup') renderSetup();
    const device = headset();
    if (!onSteam() && device && device.game && device.game.installed) await loadModkit();
  }

  // What the app knows about Gunkata on the game of the headset in use. Every page that shows it is drawn again.
  async function loadModkit() {
    state.modkitError = null;
    if (state.serial) {
      // Reading the game file on the headset takes a few seconds: say so at once.
      state.modkitChecking = true;
      rerender();
      try {
        state.modkit = await invoke('modkit_status', { serial: state.serial });
      } catch (error) {
        state.modkit = null;
        state.modkitError = error;
      }
      state.modkitChecking = false;
    } else {
      state.modkit = null;
    }
    rerender();
  }

  async function finishSetup() {
    if (state.overview && !state.overview.settings.setup_done) {
      state.overview.settings.setup_done = true;
      if (state.serial) state.overview.settings.serial = state.serial;
      try { await invoke('save_settings', { settings: state.overview.settings }); } catch (error) { /* shown again next start */ }
    }
    document.body.classList.remove('first-run');
    const pending = state.pending;
    state.pending = null;
    // The send that led here goes on, now that the game is ready for it.
    if (pending && View.kitGate(gameStatus(), View.levelNeeds(pending.context.level)).state === 'ready') {
      show(pending.page);
      return send(pending.context);
    }
    show(pending ? pending.page : 'library');
  }

  // "Send to headset" on a game that is not ready for the level: remember the send and open the setup step.
  function leadToSetup(context) {
    state.pending = { context, page: state.page === 'maintainer' ? 'maintainer' : 'library' };
    // The send that led here is not in hand any more; it starts again when setup is done.
    if (state.job && (!state.job.running || (state.job.kind === 'install' && state.job.preparing))) state.job = null;
    show('setup');
  }

  // "Patch my game". When a pack that levels on the headset need cannot be had, the job stops before anything is
  // built and the person chooses: rebuild without it (those levels are marked as needing their pack), or cancel.
  function patchGame(without) {
    const job = begin('patch', null, { errorActions: (error) => error.code === 'packs_unavailable' ? h('div', { class: 'row', id: 'packs-unavailable' },
      button('Rebuild without it', () => { state.job = null; patchGame(true); }, 'action'), button('Cancel', dismissJob, 'plain'))
      : error.code === 'game_running' ? h('div', { class: 'row', id: 'close-and-retry' }, button('Close Pistol Whip and try again', () => { state.job = null; patchGame(without); }, 'action')) : null });
    if (job) startJob('patch', without === true ? { request: { without_missing_packs: true } } : null, job);
  }

  async function confirmRestore() {
    const steam = onSteam();
    const sure = await dialog.confirm(steam
      ? 'Put Pistol Whip’s original files back?\n\nGunkata’s levels stay installed but will not work until you set Gunkata up again (Setup page). Steam’s “Verify integrity of game files” does the same.'
      : 'Copy your original game file back to the headset?\n\nGunkata’s levels will stop working until you set Gunkata up on your game again (Setup page). The backup stays on this computer.',
      { title: 'Restore original game', kind: 'warning' });
    if (!sure) return rerender();
    const job = begin('restore', null, { errorActions: (error) => error.code === 'game_running'
      ? h('div', { class: 'row' }, button('Close Pistol Whip and try again', () => { state.job = null; startJob('restore'); }, 'action')) : null });
    return job ? startJob('restore', null, job) : undefined;
  }

  // A game file the app does not know is what patching and "Restore original game" repair, from the saved original;
  // any other reason (not the store's copy, not a Quest, another version) blocks them too.
  function patchBlocked() {
    const report = blockedReport();
    return !!report && report.checks.some((check) => check.state === 'fail' && check.id !== 'game_file');
  }

  // The last step of the guide: what patching does, in plain words, the one button, and its progress.
  function patchStep(reachable) {
    const status = state.modkit;
    const pending = state.pending;
    const gate = pending ? View.kitGate(status, View.levelNeeds(pending.context.level)) : null;
    const parts = [
      h('p', { id: 'patch-explained' }, 'Gunkata’s levels use enemies, colours and obstacles that the game does not ship. This step adds them to your own copy of the game, on your headset. '
        + 'Your original game file is backed up on this computer first, and you can put it back at any time (Settings, “Restore original game”). '
        + 'It is needed once per game version: if the game is updated or reinstalled, the app asks you to do it again.'),
      h('p', { class: 'small muted' }, 'The patched file is built on this computer from your own game file; nothing of the game is downloaded or shared. It takes a few minutes and about 5 GB of free space while it runs. Pistol Whip is closed on the headset during the copy. The patch is unofficial.')];
    if (!reachable) return parts;
    if (gate && gate.state === 'update') {
      parts.push(h('p', { id: 'patch-why' }, h('strong', null, '“' + pending.context.level.title + '” needs a newer Gunkata than the one on your game. '),
        'Missing: ' + gate.missing.map(View.featureName).join(', ') + '.'));
    } else if (gate && gate.state === 'setup') {
      parts.push(h('p', { id: 'patch-why' }, h('strong', null, 'Do this once, then “' + pending.context.level.title + '” is sent to your headset.')));
    }
    if (state.modkitError) {
      parts.push(errorBox(state.modkitError), h('div', { class: 'row' }, button(state.modkitChecking ? 'Checking…' : 'Check again', loadModkit, 'plain', state.modkitChecking)));
    } else if (!status) {
      parts.push(h('p', { 'aria-live': 'polite', id: 'game-checking' }, 'Checking the game file on the headset. The first check takes a few seconds…'));
    } else {
      const kind = status.file.kind;
      const update = View.kitUpdateAvailable(status);
      const word = { stock: 'Not set up yet (original game file)', patched: update ? 'Set up, with an older Gunkata' : 'Set up', unknown: 'Unknown game file', missing: 'Game file missing' }[kind];
      parts.push(h('div', { class: 'panel', id: 'game-state' },
        h('div', { class: 'row spread' }, h('strong', null, 'Your game'), h('span', { class: 'status ' + (kind === 'patched' && !update ? 'ok' : kind === 'stock' ? '' : 'warn') }, word)),
        h('p', { class: 'small muted' }, 'Pistol Whip ' + status.game.version + ' · ' + status.file.label),
        update && status.update_note ? h('p', { id: 'kit-update' }, h('strong', null, 'Update available: '), status.update_note) : null,
        update && status.update_detail ? h('p', { class: 'small muted' }, status.update_detail) : null,
        kind === 'unknown' ? h('p', { id: 'game-unknown' }, status.backup_present
          ? 'The app does not recognise this file: it was made by another tool, or by another computer that left no record of it. Press “Patch my game” to put a known file back, built from the backup of your original on this computer. ' + View.REBUILD_TIME
          : 'The app does not recognise this file, so it will not use it as a backup, and this computer has no backup of your original. Restore the game with the tool that changed it, or reinstall Pistol Whip from the store.') : null,
        kind === 'missing' && status.backup_present ? h('p', { id: 'game-missing' }, 'The game’s data file is not on the headset: a copy to the headset did not finish (a cable that came out, a headset that switched off). Pistol Whip will not start until it has. Press “Patch my game” to copy it again; nothing that was already done is repeated. “Restore original game” in Settings puts the original back instead.') : null,
        h('div', { class: 'small muted', id: 'original-note' }, View.originalNote(status).lines.map((line) => h('p', null, line))),
        status.patcher_found ? null : h('p', null, h('span', { class: 'status bad' }, 'The patcher is not available. '), status.patcher_problem + ' Download the app again.')));
      if (!status.version_supported) {
        parts.push(h('div', { class: 'panel error', id: 'version-refused' }, h('p', null, h('strong', null, 'Gunkata cannot be set up on this game version.')),
          h('p', null, 'It is made for Pistol Whip ' + status.supported_version + ' and refuses any other version; your game is ' + status.game.version + '. Gunkata’s levels need it, so they cannot be sent to this headset until the app supports your version. Look for an update of the app (Settings).')));
      }
      const label = busy() && state.job.kind === 'patch' ? 'Working…' : kind !== 'patched' ? 'Patch my game' : update ? 'Update Gunkata on your game' : 'Patch again';
      const original = View.originalNote(status);
      parts.push(h('div', { class: 'row' },
        button(label, patchGame, kind !== 'patched' || update ? 'action' : 'plain', busy() || state.modkitChecking || !status.version_supported || !status.patcher_found || patchBlocked() || !original.rebuild),
        button(state.modkitChecking ? 'Checking…' : 'Check again', loadModkit, 'plain', busy() || state.modkitChecking)),
        h('p', { class: 'small muted' }, original.rebuild ? 'Each step is shown as it runs. If one fails or you cancel, press the button again: finished steps are not repeated.'
          : original.elsewhere ? 'There is nothing to do here: Gunkata is on your game. Building it again needs the original game file (see above).'
          : 'Patching needs the original game file (see above).'));
    }
    parts.push(jobPanel('patch'));
    return parts;
  }

  // The Setup page for the Steam copy: find it, check it, one button. As short as the Quest path.
  function steamSetupStep() {
    const steam = state.steam;
    const working = busy() && state.job.kind === 'patch';
    const parts = [
      h('p', { id: 'steam-patch-explained' }, 'Gunkata’s levels use enemies, colours and obstacles that the game does not ship. This adds them to your own copy of the game, on this PC. '
        + 'Your original files are kept beside the game folder first, and you can put them back at any time (Settings, “Restore original game”, or “Verify integrity of game files” in Steam).'),
      h('p', { class: 'small muted' }, 'Nothing is downloaded or uploaded: the change is made on this PC from your own files. It takes a minute or two. The patch is unofficial.')];
    if (state.steamError) return parts.concat(errorBox(state.steamError, h('div', { class: 'row' }, button('Check again', loadSteam, 'plain', state.steamChecking))));
    if (!steam || !steam.found || View.STEAM_REFUSED.includes(steam.state)) return parts;
    const pending = state.pending;
    if (pending) parts.push(h('p', { id: 'patch-why' }, h('strong', null, 'Do this once, then “' + pending.context.level.title + '” is installed in Pistol Whip.')));
    const ok = steam.state === 'set_up';
    parts.push(h('div', { class: 'panel', id: 'steam-state' },
      h('div', { class: 'row spread' }, h('strong', null, 'Your game'), h('span', { class: 'status ' + (ok ? 'ok' : steam.state === 'not_set_up' ? '' : 'warn') }, steam.title)),
      ok ? null : h('p', { id: 'steam-message' }, steam.message),
      ok ? null : h('p', { class: 'small muted' }, steam.hint),
      steam.patcher_found ? null : h('p', null, h('span', { class: 'status bad' }, 'Cannot set up Steam yet. '), steam.patcher_problem),
      steam.needs_steam_verify ? verifyButton() : null));
    if (steam.running) {
      parts.push(h('div', { class: 'panel', id: 'steam-running' }, h('p', null, h('strong', null, 'Pistol Whip is running.')),
        h('p', null, 'Close it first (in the headset, or quit it in Steam). Gunkata never closes the game itself.'),
        h('div', { class: 'row' }, button(state.steamChecking ? 'Checking…' : 'Close Pistol Whip and try again', async () => { await loadSteam(); if (state.steam && !state.steam.running && state.steam.can_setup) patchGame(); }, 'action', state.steamChecking || busy()))));
    } else {
      const label = working ? 'Working…' : steam.state === 'update_available' ? 'Update Gunkata' : steam.state === 'interrupted' ? 'Finish setting up' : ok ? 'Set up again' : 'Set up Gunkata';
      parts.push(h('div', { class: 'row' },
        button(label, patchGame, ok ? 'plain' : 'action', busy() || state.steamChecking || !steam.can_setup),
        button(state.steamChecking ? 'Checking…' : 'Check again', loadSteam, 'plain', busy() || state.steamChecking)),
        h('p', { class: 'small muted' }, 'Each step is shown as it runs. If you cancel, or the computer stops, press the button again: it carries on from where it stopped.'));
    }
    parts.push(jobPanel('patch'));
    return parts;
  }

  function steamDetails() {
    const steam = state.steam;
    if (!steam) return null;
    return h('div', { id: 'steam-details' },
      h('div', { class: 'row' }, button(state.steamDetails ? 'Hide details' : 'Details', () => { state.steamDetails = !state.steamDetails; rerender(); }),
        button('Choose folder…', chooseSteamFolder, 'plain', busy()),
        steam.chosen ? button('Find it through Steam again', async () => { state.steam = await invoke('steam_choose', { folder: '' }); rerender(); }, 'plain', busy()) : null),
      state.steamDetails ? h('div', { class: 'small muted' },
        steam.game_dir ? h('p', null, 'Game folder: ', h('span', { class: 'mono' }, steam.game_dir)) : null,
        steam.build_id ? h('p', null, 'Steam build ' + steam.build_id + (steam.kit_version ? ' · Gunkata ' + steam.kit_version : '')) : null,
        steam.sideloads ? h('p', null, 'Levels folder: ', h('span', { class: 'mono' }, steam.sideloads)) : null) : null);
  }

  function renderSteamSetup() {
    const steps = View.steamSetupSteps(state.steam);
    const complete = steps.every((step) => step.state === 'done');
    const firstRun = !!state.overview && !state.overview.settings.setup_done;
    const word = { done: 'Done', current: 'Do this now', todo: 'Later' };
    const pending = state.pending;
    const ready = !!pending && View.kitGate(gameStatus(), View.levelNeeds(pending.context.level)).state === 'ready';
    setChildren(page('setup'),
      h('h2', null, 'Set up Gunkata'),
      targetCards(),
      h('p', { class: 'lead' }, 'Three steps, once. You need Pistol Whip installed from Steam on this PC. Nothing else has to be installed, and nothing is uploaded.'),
      state.steam && state.steam.experimental ? h('p', { class: 'small muted', id: 'steam-experimental' }, state.steam.experimental) : null,
      h('ol', { class: 'steps setup' }, steps.map((step) => h('li', { class: step.state === 'current' ? 'running' : step.state, id: 'step-' + step.id },
        h('div', { class: 'row spread' }, h('strong', null, step.title), h('span', { class: 'status ' + (step.state === 'done' ? 'ok' : step.state === 'current' ? 'warn' : '') }, word[step.state])),
        h('div', { class: 'detail-line' }, step.detail),
        step.id === 'steam-find' ? h('div', { class: 'step-body' }, steamDetails()) : null,
        step.id === 'steam-patch' ? h('div', { class: 'step-body' }, steamSetupStep()) : null))),
      state.linkError ? errorBox(state.linkError) : null,
      h('div', { class: 'row' },
        button(state.looking || state.steamChecking ? 'Looking…' : 'Look again', loadSetup, 'plain', state.looking || state.steamChecking || busy()),
        button('Make a level', () => go('make')),
        button(ready ? 'Install “' + pending.context.level.title + '”' : complete ? 'Open the library' : firstRun ? 'Skip for now' : 'Back to the library',
          finishSetup, complete || ready ? 'action' : 'plain', busy())),
      complete ? null : h('p', { class: 'small muted' }, 'You can look at the library without finishing. Installing a level brings you back here until your game is set up.'),
      h('p', { class: 'small muted' }, 'This page stays in the list on the left as “Setup”. Nothing in the game folder is changed until you press “Set up Gunkata”.'));
    renderActivity();
  }

  function renderSetup() {
    if (onSteam()) return renderSteamSetup();
    if (steamOffered() && !target()) {
      // Both found, or neither: the two cards first; the Quest guide under them, for someone who plugs a headset in.
      return setChildren(page('setup'), h('h2', null, 'Set up Gunkata'), targetCards(),
        state.looking ? h('p', { class: 'lead', 'aria-live': 'polite' }, 'Looking for your headset and for Pistol Whip on Steam…') : null,
        h('div', { class: 'row' }, button(state.looking ? 'Looking…' : 'Look again', loadSetup, 'plain', state.looking || busy()),
          button('Skip for now', finishSetup, 'plain', busy())));
    }
    const data = state.devices;
    const steps = View.setupSteps(data, data ? data.supported_modkit_version : '', state.modkit);
    const complete = steps.every((step) => step.state === 'done');
    const reachable = steps.slice(0, 4).every((step) => step.state === 'done');
    const firstRun = !!state.overview && !state.overview.settings.setup_done;
    const word = { done: 'Done', current: 'Do this now', todo: 'Later' };
    const pending = state.pending;
    const ready = !!pending && View.kitGate(state.modkit, View.levelNeeds(pending.context.level)).state === 'ready';
    setChildren(page('setup'), 
      h('h2', null, 'Set up Gunkata'),
      targetCards(),
      h('p', { class: 'lead' }, 'Five steps, once. You need your own copy of Pistol Whip on a Quest and a USB cable that carries data. Nothing else has to be installed.'),
      state.deviceError ? errorBox(state.deviceError) : null,
      data && !data.adb.found ? errorBox({ message: data.adb.problem, hint: 'Download the app again, or install adb yourself:' }, h('ol', null, data.adb.help.map((line) => h('li', null, line)))) : null,
      h('ol', { class: 'steps setup' }, steps.map((step) => h('li', { class: step.state === 'current' ? 'running' : step.state, id: 'step-' + step.id },
        h('div', { class: 'row spread' }, h('strong', null, step.title), h('span', { class: 'status ' + (step.state === 'done' ? 'ok' : step.state === 'current' ? 'warn' : '') }, word[step.state])),
        h('div', { class: 'detail-line' }, step.detail),
        step.link ? h('div', { class: 'detail-line mono' }, step.link) : null,
        step.id === 'patch' ? h('div', { class: 'step-body' }, patchStep(reachable)) : null))),
      ownershipBox(),
      h('div', { class: 'row' },
        button(state.looking || (!data && !state.deviceError) ? 'Looking…' : 'Look again', loadSetup, 'plain', state.looking || (!data && !state.deviceError) || busy()),
        button('Make a level', () => go('make')),
        button(ready ? 'Send “' + pending.context.level.title + '” to the headset' : complete ? 'Open the library' : firstRun ? 'Skip for now' : 'Back to the library',
          finishSetup, complete || ready ? 'action' : 'plain', busy())),
      complete ? null : h('p', { class: 'small muted' }, 'You can look at the library without finishing. Sending a level to the headset brings you back here until your game is set up.'),
      h('p', { class: 'small muted' }, 'This page stays in the list on the left as “Setup”. Nothing on the headset is changed until you press “Patch my game”.'));
    renderActivity();
  }

  // ---------------------------------------------------------------- Library

  async function loadLibrary(force) {
    loadInstalledVersions();
    if (state.library && !force) return renderLibrary();
    if (state.libraryLoading) return undefined;            // a second press of Reload does not ask twice
    const token = {};
    state.libraryLoading = token;
    renderLibrary();
    let found = null;
    let failed = null;
    try {
      found = await invoke('load_library');
    } catch (error) {
      failed = error;
    }
    if (state.libraryLoading !== token) return undefined;   // "Cancel" was pressed: what is on screen stays
    state.libraryLoading = null;
    // A library that could not be read does not take away the one already on screen.
    if (found || !state.library) state.library = found;
    state.libraryError = failed;
    return renderLibrary();
  }

  function stopLoadingLibrary() {
    state.libraryLoading = null;
    renderLibrary();
  }

  // "Use a folder on this computer": pick it, make it the library, and read it. No trip through Settings.
  async function useLibraryFolder() {
    const picked = await dialog.open({ directory: true, multiple: false, title: 'Choose a folder of shared levels' });
    if (!picked) return undefined;
    return setLibrary(picked);
  }

  async function setLibrary(source) {
    state.overview.settings.index_source = source;
    try {
      await invoke('save_settings', { settings: state.overview.settings });
    } catch (error) {
      state.libraryError = error;
      return renderLibrary();
    }
    state.library = null;
    state.level = null;
    state.images.clear();
    return loadLibrary(true);
  }

  // What can be done when the library is not there: the same three or four buttons wherever that is said.
  function libraryActions(retry) {
    const own = !!(state.overview && state.overview.settings.index_source);
    return h('div', { class: 'row', id: 'library-actions' },
      retry ? button('Try again', () => loadLibrary(true), 'action', !!state.libraryLoading) : null,
      button('Use a folder on this computer…', useLibraryFolder, retry ? 'plain' : 'action'),
      own && state.overview.public_library ? button('Use the public library', () => setLibrary('')) : null,
      button('Make a level', () => go('make')));
  }

  // ---- what is installed: "Installed" and "Update available" on the library's levels

  // Which game the installed list is read from, as the backend's `installed` takes it; null while there is none to ask.
  function installedPlace() {
    if (onSteam()) return steamFound() ? { serial: '', target: 'steam' } : null;
    if (steamOffered() && !target()) return null;
    return state.serial && questFound() ? { serial: state.serial } : null;
  }

  const placeName = (where) => (where ? where.target || where.serial : '');

  // The levels on the game in use, as the backend last listed them; null when not known for this game.
  function installedNow() {
    const where = installedPlace();
    return where && state.installedLevels && state.installedLevels.place === placeName(where) ? state.installedLevels.levels : null;
  }

  // Read the list quietly: the Installed page is where its problems are said. Not while a job runs (its end asks
  // again), and not again for the same game unless `force`.
  async function loadInstalledVersions(force) {
    const where = installedPlace();
    if (!where || busy() || (!force && installedNow())) return;
    const place = placeName(where);
    let levels;
    try { levels = await invoke('installed', where); } catch (error) { return; }
    if (placeName(installedPlace()) !== place) return;
    state.installedLevels = { place, levels: levels || [] };
    if (state.page === 'mine') { renderMine(); return; }
    if (state.page !== 'library' || !state.library) return;
    if (state.level) { renderLibrary(); return; }
    drawUpdatesLine();
    refreshGrid();
  }

  function installedInfo(level) {
    return View.installedState(level, installedNow());
  }

  // At the top of the Library: how many installed levels have a newer version, and a way to them. While the
  // list shows only some levels (those, or the ones some news is about), how to see them all again.
  function drawUpdatesLine() {
    const root = document.getElementById('library-updates');
    if (!root || !state.library) return;
    const updates = View.levelsWithUpdates(state.library.levels, installedNow());
    const only = state.filters.slugs;
    const parts = [];
    if (Array.isArray(only)) {
      parts.push(h('div', { class: 'panel', id: 'library-only' }, h('div', { class: 'row spread' },
        h('span', null, state.filters.slugsWhy === 'notes' ? 'Showing the levels the news is about.' : 'Showing the levels that have a newer version.'),
        button('Show all levels', () => setFilter({ slugs: null, slugsWhy: '' })))));
    } else if (updates.length) {
      parts.push(h('div', { class: 'panel', id: 'library-update-count' }, h('div', { class: 'row spread' },
        h('span', null, h('span', { class: 'status warn' }, 'Update available: '), View.updatesLine(updates.length)),
        button(updates.length === 1 ? 'Show it' : 'Show them', () => setFilter({ slugs: updates.map((level) => level.slug), slugsWhy: 'updates' }), 'action'))));
    }
    setChildren(root, ...parts);
  }

  // Every level is a Gunkata level, so a card says nothing about what it needs of the game: only its world and its audio.
  function tags(level) {
    return (level.tags || []).map((tag) => h('span', { class: 'tag theme' }, tag)).concat(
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
    renderActivity();
    const scroller = document.querySelector('main');
    if (scroller) scroller.scrollTop = 0;
  }

  // ---- sending: one click, and one dialog when the song is not on this computer yet

  // What is being sent: a library level, or a submission under review (then `review` is its folder).
  function contextOf(level, review) {
    return { slug: level.slug, level, review: review ? review.folder : null };
  }

  function sendRequest(context, extra) {
    const request = Object.assign({ slug: context.slug, audio: '', serial: onSteam() ? '' : state.serial, ignore_requirements: false, replace_existing: false,
      allow_rebuild: false, review: context.review, target: onSteam() ? 'steam' : '' }, extra || {});
    delete request.saveOnly;
    return request;
  }

  // Hand a send to the backend. `job` is the one made at the click; a send that follows something else makes its own.
  function startSend(context, extra, job) {
    state.song = null;
    const saveOnly = !!(extra && extra.saveOnly);
    job = job || begin('install', context, { saveOnly });
    if (!job) return null;
    job.errorActions = (error) => {
      if (error.code === 'needs_setup' || error.code === 'needs_kit_update') {
        return h('div', { class: 'row' }, button(error.code === 'needs_setup' ? 'Set up Gunkata on your game' : 'Update Gunkata on your game', () => leadToSetup(context), 'action'));
      }
      if (error.code === 'game_running') {
        return h('div', { class: 'row' }, button('Close Pistol Whip and try again', () => startSend(context, extra), 'action'));
      }
      if (error.code === 'already_installed') {
        return h('div', { class: 'row' }, button('Replace', () => startSend(context, Object.assign({}, extra, { replace_existing: true })), 'action'));
      }
      // The one question a level with enemies of its own asks. Yes: the game file is rebuilt, and the send goes on by itself.
      if (error.code === 'needs_pack_rebuild') {
        return h('div', { class: 'row', id: 'pack-rebuild' },
          button(onSteam() ? 'Add them and install the level' : 'Rebuild my game file and send the level', () => startSend(context, Object.assign({}, extra, { allow_rebuild: true })), 'action'),
          button('Not now', dismissJob));
      }
      return null;
    };
    return startJob('install', { request: sendRequest(context, extra), saveOnly }, job);
  }

  const AUDIO_FILTERS = [{ name: 'Audio', extensions: ['mp3', 'ogg', 'flac', 'wav', 'm4a', 'aac', 'aiff'] }];

  async function pickFile() {
    return dialog.open({ multiple: false, title: 'Choose your copy of the song', filters: AUDIO_FILTERS });
  }

  // Whether the game on the headset is ready for this level. If Gunkata is not on it, or is older than the level
  // needs, the send waits and the setup step opens. When the app does not know, the backend decides at install time.
  async function gameReady(context, job) {
    if (onSteam()) {
      if (!state.steam) {
        try { state.steam = await invoke('steam_status'); } catch (error) { state.steamError = error; }
      }
    } else if (!state.modkit && !state.modkitError && state.serial) {
      try { state.modkit = await invoke('modkit_status', { serial: state.serial }); } catch (error) { state.modkitError = error; }
    }
    if (job && !current(job)) return false;
    const gate = View.kitGate(gameStatus(), View.levelNeeds(context.level));
    if (gate.state === 'setup' || gate.state === 'update') {
      leadToSetup(context);
      return false;
    }
    if (gate.state === 'app') {
      if (job) dropJob(job);           // the level page says that the app itself is too old for it
      else rerender();
      return false;
    }
    return true;
  }

  // "Send to headset". The click is answered at once (`begin`): the button is disabled, the stages are on screen.
  // Then the game must be ready; then the backend says how the song would be had, and only when it cannot be had
  // does the app ask. Saving a ZIP does not touch the headset and is not held back.
  async function send(context, extra) {
    state.linkError = null;
    const saveOnly = !!(extra && extra.saveOnly);
    const job = begin('install', context, { saveOnly });
    if (!job) return undefined;
    if (!saveOnly && !(await gameReady(context, job))) return undefined;
    if (!current(job)) return undefined;
    let plan;
    try {
      plan = await invoke('song_plan', { slug: context.slug, review: context.review });
    } catch (error) {
      return endJob(job, { error });
    }
    if (!current(job)) return undefined;
    const decision = View.songDecision(plan, state.overview.settings);
    if (decision === 'go') return startSend(context, extra, job);
    if (decision === 'pick') {
      const picked = await pickFile();
      if (!current(job)) return undefined;
      return picked ? startSend(context, Object.assign({}, extra, { audio: picked }), job) : dropJob(job);
    }
    // The dialog asks how the song is to be had; nothing runs while it is open.
    state.song = { context, plan, extra: extra || {}, failure: null, never: false };
    return dropJob(job);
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
    if (!song || !path || busy()) return;
    if (song.never) await saveChoice('manual');
    startSend(song.context, Object.assign({}, song.extra, { audio: path }));
  }

  // Install or update the song helper: a job like any other, with its stages, a bar that follows the download, and
  // Cancel. `then` runs once it is there (the send that was waiting for it).
  function helperJob(action, then, failed) {
    const job = begin(action === 'update' ? 'helper_update' : 'helper_install', null, {
      onDone: async (status) => {
        state.overview.song_helper = status;
        if (then) await then(status);
      },
      onFail: failed || null,
    });
    if (job) startJob(job.kind, {}, job);
    return job;
  }

  function installHelper(action) {
    const song = state.song;
    if (!song) return;
    song.error = null;
    helperJob(action, async () => {
      await saveChoice('helper');
      if (state.song === song) startSend(song.context, song.extra);
    }, (error) => { song.error = error; });
  }

  function closeSongDialog() {
    // A helper that is being installed for this dialog is called off with it.
    if (busy() && (state.job.kind === 'helper_install' || state.job.kind === 'helper_update')) cancelJob();
    state.song = null;
    rerender();
  }

  function renderSongDialog() {
    const root = document.getElementById('overlay');
    if (!root) return;
    const song = state.song;
    root.classList.toggle('open', !!song);
    if (!song) return root.replaceChildren();
    const level = song.context.level;
    const link = song.plan.source_url || (song.plan.backup_urls || [])[0] || '';
    const links = [song.plan.source_url].concat(song.plan.backup_urls || []).filter(Boolean);
    const recording = song.plan.recording || View.recordingLine(level);
    const failure = song.failure;
    const helper = state.overview.song_helper || {};
    const working = busy() && (state.job.kind === 'helper_install' || state.job.kind === 'helper_update') ? state.job : null;
    const never = h('input', { type: 'checkbox', id: 'song-never', checked: !!song.never });
    never.addEventListener('change', () => { song.never = never.checked; });
    const pageUrl = level.page;
    const progress = working ? h('div', { id: 'helper-progress', 'aria-live': 'polite' }, ...progressParts(working, { stage: 'helper-stage' })) : null;
    const helperHalf = failure ? null : h('div', { class: 'half', id: 'song-helper-half' },
      h('h3', null, 'Install the helper'),
      link ? h('p', null, 'Gunkata fetches each song from the link its level was built with' + (links.length > 1 ? ', or from its backup links when that one does not play where you are' : '') + '. That needs a small free helper (yt-dlp). Gunkata will fetch songs for you from now on.')
        : h('p', null, 'This level has no link to its recording yet, so there is nothing to fetch. Add the file yourself.'),
      link && helper.installable === false ? h('p', { class: 'small muted' }, 'There is no helper for this kind of computer. If you install yt-dlp yourself, the app will find it.') : null,
      progress,
      song.error ? errorBox(song.error) : null,
      link ? h('div', { class: 'row' }, button(working ? 'Working…' : 'Install', () => installHelper('install'), 'action', busy() || helper.installable === false)) : null,
      link ? h('p', { class: 'small muted' }, 'It is downloaded from the yt-dlp project, checked, and kept outside the app. You can update or remove it in Settings. You are responsible for having the right to the audio you fetch.') : null);
    const manualHalf = h('div', { class: 'half', id: 'song-manual-half' },
      h('h3', null, 'Get it yourself'),
      h('p', { id: 'song-recording' }, 'It needs this recording: ', h('strong', null, recording), '.'),
      links.length ? h('p', null, links.length > 1 ? 'It can be found at these links:' : 'It can be found at this link:') : null,
      ...links.map((url) => h('div', { class: 'row song-link' }, h('span', { class: 'mono link' }, url), button('Open link', () => openUrl(url)))),
      h('div', { class: 'drop', id: 'song-drop' }, h('p', null, 'Drop the song file here'), button('Choose file…', async () => useFile(await pickFile()), failure || !link ? 'action' : 'plain', busy())),
      h('p', { class: 'small muted' }, 'You can get the song anywhere: Gunkata recognises the right recording by its sound and lines it up. Your file is not changed.'));
    setChildren(root, h('div', { class: 'dialog', role: 'dialog', 'aria-modal': 'true', 'aria-labelledby': 'song-title' },
      h('h2', { id: 'song-title' }, failure ? 'The song could not be fetched' : 'This level needs its song'),
      failure ? h('div', { class: 'panel error', role: 'alert', id: 'song-reason' }, h('p', null, h('strong', null, failure.reason)),
        failure.detail ? h('p', { class: 'small' }, failure.detail) : null,
        h('div', { class: 'row' },
          failure.update ? button(working ? 'Working…' : 'Update the helper and try again', () => installHelper('update'), 'plain', busy()) : null,
          failure.retry ? button('Try again', () => startSend(song.context, song.extra), 'plain', busy()) : null,
          failure.report && pageUrl ? button('Report this level’s link as broken', () => openUrl(pageUrl)) : null),
        progress,
        song.error ? errorBox(song.error) : null) : null,
      h('div', { class: 'halves' + (failure ? ' one' : '') }, helperHalf, manualHalf),
      h('div', { class: 'row spread' },
        failure ? h('span') : h('label', { class: 'inline', for: 'song-never' }, never, ' Don’t ask again — I’ll always add files myself'),
        button(working ? 'Cancel and close' : 'Close', closeSongDialog))));
  }

  // A file dropped on the window: into the open dialog, or onto the level being looked at.
  function droppedFile(paths) {
    const path = (paths || [])[0];
    if (!path || busy() || !gameThere()) return;
    if (state.song) return useFile(path);
    if (state.page === 'library' && state.level) return sendFile(contextOf(state.level), path);
    if (state.page === 'maintainer' && state.review && state.review.level) return sendFile(contextOf(state.review.level, state.review), path);
    return undefined;
  }

  // A file the person chose or dropped for this level: sent at once, if the game is ready for the level.
  async function sendFile(context, path) {
    if (!path) return undefined;
    const job = begin('install', context);
    if (!job) return undefined;
    if (!(await gameReady(context, job)) || !current(job)) return undefined;
    return startSend(context, { audio: path }, job);
  }

  // Shown on a level only when the game on the headset cannot play it as it is: exactly which of Gunkata's
  // features are missing, and the one thing to do about it.
  function kitNotice(level, context) {
    const gate = View.kitGate(gameStatus(), View.levelNeeds(level));
    if (gate.state === 'ready' || gate.state === 'unknown') return null;
    if (gate.state === 'setup') {
      return h('div', { class: 'panel', id: 'kit-notice' }, h('p', null, h('strong', null, 'Gunkata is not set up on your game yet.'),
        ' Sending a level starts with that step: it is needed once per game version.'),
        h('div', { class: 'row' }, button('Set up Gunkata on your game', () => leadToSetup(context), 'action', busy())));
    }
    const names = gate.missing.map(View.featureName).join(', ');
    if (gate.state === 'app') {
      return h('div', { class: 'panel error', id: 'kit-notice' }, h('p', null, h('strong', null, 'This level needs a newer version of the Gunkata app.')),
        h('p', null, 'It uses ' + names + ', which this version of the app cannot add to your game. Update the app (Settings, “Updates”), then update Gunkata on your game.'));
    }
    return h('div', { class: 'panel', id: 'kit-notice' }, h('p', null, h('strong', null, 'This level needs a newer Gunkata than the one on your game.'),
      ' It uses ' + names + ', which your game does not have yet. Updating builds the patch again from the backup of your original.'),
      h('div', { class: 'row' }, button('Update Gunkata on your game', () => leadToSetup(context), 'action', busy())));
  }

  // The progress of a send, on the level's own page: every stage by name, one bar, the stage in words, and Cancel.
  // It is there from the click on, before the backend has answered.
  function sendPanel(context) {
    const job = state.job;
    if (!job || job.kind !== 'install' || !sameContext(job.context, context)) return null;
    const song = View.songFailure(job.error);
    return h('div', { class: 'panel', 'aria-live': 'polite', id: 'send-panel' },
      job.running || job.result ? h('ol', { class: 'steps compact', id: 'send-stages' }, job.steps.map((step) => h('li', { class: step.state }, step.label))) : null,
      ...progressParts(job, { stage: 'send-stage' }),
      job.result ? h('div', { class: 'panel success' }, h('p', null, h('strong', null, job.result.message))) : null,
      steamAfter(job),
      job.note ? h('p', { class: 'muted', id: 'job-note' }, job.note) : null,
      job.error && !song ? errorBox(job.error, job.errorActions ? job.errorActions(job.error) : null) : null,
      job.error && song && !state.song ? errorBox(job.error, h('div', { class: 'row' }, button('Add the song…', () => openSongDialog(context, song), 'action'))) : null);
  }

  async function saveZip(context) {
    if (busy()) return;
    const target = await dialog.save({ title: 'Save the level ZIP', defaultPath: 'Gunkata-' + context.slug + '.zip',
      filters: [{ name: 'ZIP', extensions: ['zip'] }] });
    if (!target) return;
    send(context, { serial: '', save_to: target, saveOnly: true });
  }

  function songNote(level) {
    if (level.audio_included) return 'The audio comes with this level: its submitter declared the right to share it (' + (level.audio_licence || 'see the level’s page') + ').';
    if (View.sourceLinks(level).length > 1) return 'The song is not part of the level. It is fetched from the first link below; when that one does not play where you are, from the backup links in order. Or you add your own file of it from anywhere.';
    if (level.source && level.source.url) return 'The song is not part of the level. It is fetched from the link below, or you add your own file.';
    return 'The song is not part of the level, and the level has no link to it yet: you add your own file.';
  }

  // Levels may bring enemies of their own unless that has been switched off for everyone (the remote config).
  const packsOff = (level) => View.ownPacks(level).length > 0 && !!state.overview && state.overview.packs_enabled === false;

  // The enemies a level brings: each pack with its picture and who made it. A maintainer also sees its figures.
  function packsPanel(level, prefix, review) {
    const packs = View.ownPacks(level);
    if (!packs.length) return [];
    return [h('h3', null, packs.length === 1 ? 'Its own enemies' : 'Its own enemies (' + packs.length + ' packs)'),
      h('div', { id: 'level-packs' }, packs.map((pack) => h('div', { class: 'panel pack' },
        pack.preview ? image(prefix + pack.preview, 'pack-preview', review) : null,
        h('p', null, h('strong', null, pack.name || pack.id), pack.author ? ' by ' + pack.author : ''),
        pack.description ? h('p', { class: 'small' }, pack.description) : null,
        review ? h('p', { class: 'small muted pack-stats' }, View.packLine(pack, true) + (pack.license ? ' · ' + pack.license : '')) : null))),
      packsOff(level) ? h('div', { class: 'panel error', id: 'packs-off' }, h('p', null, h('strong', null, 'This level is not available right now.')),
          h('p', null, 'It brings its own enemies, and adding enemies to the game is switched off for the moment while a problem is looked at. Levels without their own enemies work as before.'))
        : h('p', { class: 'small muted', id: 'packs-note' }, onSteam()
          ? 'The app adds them to your game the first time you install the level. ' + View.REBUILD_TIME_STEAM + ' They are data only, checked before use; nothing in a pack is run.'
          : 'The app adds them to your game the first time you send the level, from the backup of your original. ' + View.REBUILD_TIME + ' They are data only, checked before use; nothing in a pack is run.')];
  }

  function levelDetail(level, review) {
    const counts = level.counts || {};
    const enemies = Object.entries(counts.enemies || {}).map(([name, count]) => name + ' ' + count).join(', ');
    const device = headset();
    const steam = onSteam();
    const context = contextOf(level, review);
    const rated = review ? null : rating(level);
    const prefix = review ? review.name + '/' : '';
    const back = review ? button('← All submissions', () => { state.review = null; renderMaintainer(); })
      : button('← All levels', () => { state.level = null; renderLibrary(); });
    const link = level.source && level.source.url;
    // A library level that is on the game in use: "Installed", or "Update available" with both versions.
    const info = review ? { state: 'none' } : installedInfo(level);
    const said = View.installedText(info, steam);
    const update = info.state === 'update';
    const notes = level.release_notes ? h('p', { class: 'release-notes', id: 'release-notes' }, level.release_notes) : null;
    return [
      h('div', { class: 'row' }, back),
      h('div', { class: 'detail' },
        poster(level, prefix, !!review, 'cover', 'Poster for ' + level.title),
        h('div', null,
          h('h2', null, (review ? 'REVIEW – ' : '') + level.title),
          h('p', { class: 'muted' }, View.songLine(level) + ' · ' + View.clock(level.duration_seconds)
            + (level.tempo_bpm ? ' · ' + level.tempo_bpm + ' BPM' : '') + ' · mapped by ' + (level.mapper || 'unknown')),
          h('p', null, level.description),
          h('p', null, tags(level)),
          rated ? h('p', { id: 'rating' }, h('span', { class: 'stars' }, View.ratingText(rated)), ' ',
            button('Rate this level', () => openUrl(rated.thread))) : null,
          said ? h('p', { id: 'level-installed' }, h('span', { class: 'status ' + said.kind }, said.word), ' ' + said.detail) : null,
          h('div', { class: 'row' }, button(busy() && state.job.kind === 'install' && sameContext(state.job.context, context) ? 'Working…'
              : review ? 'Install as test level' : update ? 'Update' : steam ? 'Install in Pistol Whip' : 'Send to headset',
            // "Update" sends the new version over the old one: the old copy is removed as part of the send.
            () => (update ? send(context, { replace_existing: true }) : send(context)), 'action', busy() || !gameThere() || packsOff(level)),
            button('Use my own file…', async () => sendFile(context, await pickFile()), 'plain', busy() || !gameThere() || packsOff(level)),
            button('Save as ZIP…', () => saveZip(context), 'plain', busy())),
          steam ? (steamFound() ? h('p', { class: 'small muted' }, 'To Pistol Whip on Steam, on this PC. You can also drop a song file on this window.')
              : h('p', null, 'Pistol Whip on Steam was not found. ', button('Open Setup', () => go('setup'))))
            : !steamOffered() || target() ? (device ? h('p', { class: 'small muted' }, 'To ' + (device.model || device.serial) + '. The game is closed on the headset before copying. You can also drop a song file on this window.')
              : h('p', null, 'No headset is selected. ', button('Open the Device page', () => go('device'))))
            : h('p', null, 'Choose where you play first. ', button('Open Setup', () => go('setup'), 'action')),
          // Beside the poster while there is room: the pictures together, the text under them.
          h('div', { class: 'frames' }, level.previews.map((path, at) => image(prefix + path, '', !!review, 'Picture ' + (at + 1) + ' from ' + level.title))))),
      steam ? steamBlock() : ownershipBox(),
      gameThere() ? kitNotice(level, context) : null,
      sendPanel(context),
      // What changed in this version: in the update offer when there is one, else under its own heading.
      update ? h('div', { class: 'panel', id: 'level-update' }, h('p', null, h('strong', null, 'Update available' + (info.available ? ': version ' + info.available : '') + '.'),
        (info.installed ? ' You have version ' + info.installed + '.' : ' ' + said.detail) + ' “Update” sends the new version and removes the old copy.'), notes) : null,
      !update && notes ? h('h3', null, level.version ? 'What changed in version ' + level.version : 'What changed') : null,
      !update ? notes : null,
      state.linkError ? errorBox(state.linkError) : null,
      ...packsPanel(level, prefix, !!review),
      h('h3', null, 'The song'),
      h('p', null, songNote(level)),
      h('p', { class: 'small', id: 'level-recording' }, 'The recording: ' + View.recordingLine(level) + '.'),
      link ? h('div', { class: 'row' }, h('span', { class: 'mono link' }, link), button('Open link', () => openUrl(link))) : null,
      ...(level.backup_sources || []).length ? [h('p', { class: 'small muted', id: 'backup-links' }, 'Backup links: the same recording elsewhere, tried in order when the link above does not play where you are.')]
        .concat(View.sourceLinks(level).filter((url) => url !== link).map((url) => h('div', { class: 'row backup-link' }, h('span', { class: 'mono link' }, url), button('Open link', () => openUrl(url))))) : [],
      h('h3', null, 'Your game'),
      h('p', null, 'Like every level here, it needs Gunkata set up on your game (Setup page).'),
      h('p', { class: 'small muted' }, View.sequencesNote(level, steam)),
      h('h3', null, 'The workout'),
      level.workout ? h('dl', { class: 'facts', id: 'workout-facts' }, View.workoutFacts(level).flatMap(([name, value]) => [h('dt', null, name), h('dd', null, value)]))
        : h('p', { id: 'workout-facts' }, 'Not measured for this level (it was shared before levels carried a workout summary). Length ' + View.clock(level.duration_seconds) + '.'),
      View.intensity(level) ? h('p', { class: 'small muted', id: 'intensity-rule' }, View.INTENSITY_RULE) : null,
      h('p', { class: 'small muted' }, [(level.difficulties || []).join(', '), enemies && 'Targets: ' + enemies,
        counts.placed_triangles && counts.placed_triangles.toLocaleString() + ' scenery triangles', level.version && 'Version ' + level.version, level.added && 'Added ' + level.added]
        .filter(Boolean).join(' · ')),
    ];
  }

  function card(level) {
    const rated = rating(level);
    // The poster carries the title in its art; the lines under it say what the art does not.
    const said = View.installedText(installedInfo(level), onSteam());
    const art = poster(level);
    if (said) art.append(h('span', { class: 'tag badge ' + (said.kind === 'warn' ? 'update' : 'good') }, said.word));
    const label = View.featuredLabel(level, (state.overview || {}).featured);
    if (label) art.append(h('span', { class: 'tag badge featured' }, label));
    return h('button', { class: 'card', onclick: () => openLevel(level), 'data-slug': level.slug, title: level.title },
      art,
      h('div', { class: 'body' }, h('div', { class: 'title' }, level.title),
        h('div', { class: 'muted small' }, View.songLine(level)),
        ...workoutLines(level),
        h('div', { class: 'small stars' }, rated && rated.count ? View.ratingText(rated) : '')));
  }

  // Two lines on a card: the length and the intensity word, then squats a minute. A level without the numbers says so.
  function workoutLines(level) {
    const lines = View.workoutCard(level);
    const word = View.intensity(level);
    const length = h('span', { class: 'muted' }, View.clock(level.duration_seconds) + ' · ');
    if (!lines.length) return [h('div', { class: 'small workout' }, length, h('span', { class: 'muted' }, 'Workout not measured')), h('div', { class: 'small' }, '')];
    return [h('div', { class: 'small workout' }, length, h('span', { class: word ? 'effort-' + word : '' }, lines.length > 1 ? lines[0] : '')),
      h('div', { class: 'small muted' }, lines[lines.length - 1])];
  }

  // The grid draws only the rows near what is on screen, so a library of hundreds of levels stays light.
  function drawGrid() {
    const grid = document.getElementById('library-grid');
    if (!grid || !state.shown) return;
    const scroller = document.querySelector('main');
    const width = grid.clientWidth || 880;
    const { columns, rowHeight, cardHeight } = View.posterGrid(width, CARD_WIDTH, CARD_GAP, CARD_BODY);
    const offset = ((scroller && scroller.scrollTop) || 0) - (grid.offsetTop || 0);
    const view = View.windowRows(offset, (scroller && scroller.clientHeight) || 800, rowHeight, columns, state.shown.length);
    const key = [view.first, view.last, columns, rowHeight, state.shownKey].join(':');
    if (grid.dataset.window === key) return;
    grid.dataset.window = key;
    grid.style.paddingTop = view.padTop + 'px';
    grid.style.paddingBottom = view.padBottom + 'px';
    grid.style.gridTemplateColumns = 'repeat(' + columns + ', 1fr)';
    setChildren(grid, ...state.shown.slice(view.first, view.last).map((level) => {
      const node = card(level);
      node.style.height = cardHeight + 'px';      // the poster at the column's width, and the lines under it
      return node;
    }));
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
        select('filter-tag', 'World', f.tag, [['', 'Any world']].concat(found.tags.map((tag) => [tag, tag])), (value) => setFilter({ tag: value })),
        select('filter-difficulty', 'Difficulty', f.difficulty, [['', 'Any difficulty']].concat(found.difficulties.map((name) => [name, name])), (value) => setFilter({ difficulty: value })),
        select('filter-length', 'Length', length, LENGTHS.map((item) => [item[0], item[1]]), (value) => {
          const item = LENGTHS.find((entry) => entry[0] === value) || LENGTHS[0];
          setFilter({ minSeconds: item[2], maxSeconds: item[3] });
        }),
        select('filter-intensity', 'Intensity', f.intensity, [['', 'Any intensity']].concat(View.INTENSITIES.map(([key, name]) => [key, name + ' intensity'])),
          (value) => setFilter({ intensity: value })),
        select('filter-moves', 'Squats and leans', f.moves, [['', 'Any squats and leans'], ['few', 'Under ' + View.MOVES_SPLIT.toFixed(1) + ' squats and leans a minute'],
          ['many', View.MOVES_SPLIT.toFixed(1) + ' or more squats and leans a minute']], (value) => setFilter({ moves: value })),
        select('filter-audio', 'Audio', f.audio, [['all', 'Any audio'], ['included', 'Audio included'], ['link', 'Fetched from link']], (value) => setFilter({ audio: value }))));
  }

  // Filter, sort and redraw the cards without rebuilding the controls (so typing in the search box keeps its place).
  function refreshGrid() {
    const all = state.library.levels;
    state.shown = View.featureFirst(View.sortLevels(View.filterLevels(all, state.filters), state.sort, state.library.ratings && state.library.ratings.levels),
      (state.overview || {}).featured, state.sort);
    state.shownKey = (state.shownKey || 0) + 1;
    const count = document.getElementById('library-count');
    if (count) count.textContent = state.shown.length === all.length ? all.length + ' levels' : state.shown.length + ' of ' + all.length + ' levels';
    const none = document.getElementById('library-none');
    if (none) none.classList.toggle('hidden', state.shown.length > 0);
    drawGrid();
  }

  function renderLibrary() {
    const root = page('library');
    if (state.level) {
      setChildren(root, ...levelDetail(state.level).filter(Boolean));
      return renderActivity();
    }
    const loading = !!state.libraryLoading;
    const parts = [h('div', { class: 'row spread' }, h('h2', null, 'Library'),
      h('div', { class: 'row' }, loading ? button('Cancel', stopLoadingLibrary) : null,
        button(loading ? 'Loading…' : 'Reload', () => { state.images.clear(); loadLibrary(true); }, 'plain', loading)))];
    const error = state.libraryError;
    const offer = updateOffer();
    if (offer) parts.push(offer);
    if (loading && !state.library) parts.push(h('p', { class: 'lead', 'aria-live': 'polite', id: 'library-loading' }, 'Reading the level library…'));
    if (error && !loading) {
      // Not always an error: no public library address may be built into this version yet.
      const none = error.code === 'no_library';
      const known = typeof error === 'object' && error.message;
      parts.push(h('div', { class: 'panel' + (none ? '' : ' error'), id: 'library-trouble', role: none ? null : 'alert' },
        h('p', null, h('strong', null, none ? 'There is no public level library yet.' : known ? error.message : 'The level library could not be read: ' + String(error))),
        h('p', null, none ? 'When one opens, it will appear here without you doing anything. Until then the app works with a folder of shared levels on this computer, or with a level you make yourself.'
          : (known && error.hint) || 'Try again, or use a folder of levels on this computer.'),
        state.library ? h('p', { class: 'small muted' }, 'The levels below are the ones that were on screen before.') : null,
        libraryActions(!none)));
    }
    if (state.library) {
      const saved = state.library.how === 'offline';
      const problem = state.library.problem;
      if (saved && !error) {
        parts.push(h('div', { class: 'panel', id: 'library-saved' },
          h('p', null, h('strong', null, 'Showing a saved copy of the library.'), ' ' + (problem ? problem.message + ' ' + (problem.hint || '') : 'The library could not be reached.')),
          h('p', { class: 'small muted' }, 'Levels you have already sent still work; a level you have not fetched yet needs the library back.'),
          libraryActions(true)));
      }
      parts.push(h('div', { id: 'library-updates' }),
        h('p', { class: 'lead' }, (state.library.title || 'Levels') + ' · ', h('span', { id: 'library-count' }, '')),
        libraryControls(state.library.levels),
        h('p', { class: 'muted hidden', id: 'library-none' }, 'No levels match. ',
          button('Clear filters', () => { state.filters = { tag: '', difficulty: '', audio: 'all', minSeconds: 0, maxSeconds: 0, query: '', intensity: '', moves: '' }; renderLibrary(); })),
        h('div', { class: 'grid virtual', id: 'library-grid' }),
        h('p', { class: 'small muted' }, 'Want one for your own song? ', button('Make a level', () => go('make'))));
    }
    setChildren(root, ...parts);
    if (state.library) { drawUpdatesLine(); refreshGrid(); }
    return renderActivity();
  }

  // A newer Gunkata is in this app than the one on the game in use: one line and one button, on either target.
  function updateOffer() {
    const steam = onSteam();
    const note = steam ? state.steam && state.steam.state === 'update_available' && state.steam.update_note
      : View.kitUpdateAvailable(state.modkit) && state.modkit.update_note;
    if (!note) return null;
    const detail = steam ? state.steam.hint : state.modkit.update_detail;
    return h('div', { class: 'panel', id: 'kit-update-offer' }, h('div', { class: 'row spread' },
      h('span', null, h('strong', null, 'Update available: '), note),
      button(busy() && state.job.kind === 'patch' ? 'Working…' : steam ? 'Update Gunkata' : 'Update Gunkata on your game', () => { go('setup'); patchGame(); }, 'action', busy())),
      detail ? h('p', { class: 'small muted' }, detail) : null);
  }

  // ---------------------------------------------------------------- Installed

  // An installed level the library knows (the app names it "Gunkata-" and the level's slug) gets its poster beside it.
  function installedLevel(level, text) {
    const known = level.stem && state.library && (state.library.levels || []).find((entry) => entry.slug === level.stem);
    return known ? h('div', { class: 'installed-level' }, poster(known, '', false, '', 'Poster for ' + known.title), text) : text;
  }

  async function loadInstalled() {
    const root = page('installed');
    const steam = onSteam();
    const where = steam ? { serial: '', target: 'steam' } : { serial: state.serial };
    const head = [h('div', { class: 'row spread' }, h('h2', null, 'Installed'), button('Refresh', loadInstalled)),
      h('p', { class: 'lead' }, steam ? 'Custom levels in Pistol Whip’s levels folder on this PC. The app names the ones it installs “Gunkata-” and the level’s short name.'
        : 'Custom levels in the game’s folder on the headset. The app names the ones it sends “Gunkata-” and the level’s short name.')];
    if (steam && !steamFound()) {
      return setChildren(root, ...head, h('div', { class: 'panel' }, h('p', null, 'Pistol Whip on Steam was not found. '), button('Open Setup', () => go('setup'), 'action')));
    }
    if (!steam && steamOffered() && !target()) {
      return setChildren(root, ...head, h('div', { class: 'panel' }, h('p', null, 'Choose where you play first. '), button('Open Setup', () => go('setup'), 'action')));
    }
    if (!steam && !state.serial) {
      return setChildren(root, ...head, h('div', { class: 'panel' }, h('p', null, 'No headset is selected. '), button('Open the Device page', () => go('device'), 'action')));
    }
    setChildren(root, ...head, h('p', { 'aria-live': 'polite' }, steam ? 'Reading the levels folder…' : 'Reading the headset…'));
    let levels;
    try {
      levels = await invoke('installed', where);
    } catch (error) {
      return setChildren(root, ...head, errorBox(error, h('div', { class: 'row' }, button('Try again', loadInstalled, 'action'))));
    }
    state.installedLevels = { place: placeName(where), levels };
    const notice = h('div', { id: 'installed-notice' });
    // Enemies a removed level leaves in the game: kept unless the person asks (taking them out rebuilds the game file).
    const leftBehind = () => {
      const packs = state.orphans || [];
      if (!packs.length) return null;
      const names = packs.map((pack) => View.packLine(pack)).join(', ');
      return h('div', { class: 'panel', id: 'orphan-packs' },
        h('p', null, h('strong', null, 'The level is removed. Its enemies are still in your game: ' + names + '.')),
        h('p', null, 'No level on the headset needs them now. Keeping them costs nothing and makes sending the level again quick. To take them out, ' + View.REBUILD_TIME),
        h('div', { class: 'row' }, button('Keep them', () => { state.orphans = null; draw(); }, 'action', busy()),
          button('Take them out of my game', () => { state.orphans = null; syncPacks(); draw(); }, 'plain', busy())));
    };
    // Levels whose enemies the game file was rebuilt without ("Rebuild without it"): they do not work as they are.
    const needsPack = () => {
      const lacking = levels.filter((level) => level.needs_pack);
      if (!lacking.length) return null;
      const names = lacking.map((level) => '“' + (level.title || level.name) + '”').join(', ');
      return h('div', { class: 'panel', id: 'needs-pack' },
        h('p', null, h('strong', null, (lacking.length === 1 ? 'This level needs its enemy pack: ' : 'These levels need their enemy packs: ') + names + '.')),
        h('p', null, 'The game file on your headset does not hold ' + (lacking.length === 1 ? 'its' : 'their') + ' enemies: it was rebuilt without them because the pack could not be found, or the level was copied here by another tool. '
          + (lacking.length === 1 ? 'It does' : 'They do') + ' not work until you send ' + (lacking.length === 1 ? 'it' : 'them') + ' again from the library, which fetches the pack and adds it to your game.'),
        h('div', { class: 'row' }, button(state.removing === 'needs-pack' ? 'Removing…' : lacking.length === 1 ? 'Remove it from the headset' : 'Remove them from the headset', () => removeLacking(lacking), 'plain', !!state.removing || busy()),
          button('Open the library', () => go('library'), 'plain')));
    };
    const draw = () => {
      const working = !!state.removing;
      const rows = View.olderCopies(levels).map(({ level, older, tidy }) => h('tr', null,
        h('td', null, installedLevel(level, h('div', null, h('div', null, h('strong', null, level.title || level.name)), h('div', { class: 'mono muted' }, level.name),
          older ? h('div', { class: 'small' }, h('span', { class: 'status warn' }, 'Older copy'), ' of a level that is on the headset in a newer one.') : null,
          level.needs_pack ? h('div', { class: 'small needs-pack' }, h('span', { class: 'status warn' }, 'Needs its enemy pack'), ' The game file on your headset does not hold this level’s enemies, so it will not work. Send it again from the library to add them, or remove it.') : null,
          tidy ? h('div', { class: 'row tidy' }, button(state.removing === 'older:' + level.stem ? 'Removing…' : 'Remove older versions of this level', () => removeOlder(level, tidy), 'plain', working),
            h('span', { class: 'small muted' }, tidy === 1 ? '1 older copy is on the headset too.' : tidy + ' older copies are on the headset too.')) : null))),
        h('td', null, level.location === 'mix' ? 'Imported' : 'Waiting for the game’s next start'),
        h('td', null, button(state.removing === level.location + ':' + level.name ? 'Removing…' : 'Remove', () => remove(level), 'danger', working))));
      setChildren(root, ...head, notice, needsPack(), leftBehind(), jobPanel('packs_sync'), levels.length
        ? h('table', null, h('thead', null, h('tr', null, h('th', null, 'Level'), h('th', null, 'State'), h('th', null, ''))), h('tbody', null, rows))
        : h('div', { class: 'panel' }, h('p', { class: 'muted' }, steam ? 'No custom levels in Pistol Whip yet.' : 'No custom levels on this headset yet.'),
          h('div', { class: 'row' }, button('Open the library', () => go('library'), 'action'), button('Make a level', () => go('make')))));
    };
    // The button says "Removing…" and every Remove is disabled from the click until the headset has answered.
    const removing = async (key, work) => {
      if (state.removing) return;
      state.removing = key;
      notice.replaceChildren();
      draw();
      try {
        await work();
        state.removing = '';
        loadInstalled();
      } catch (error) {
        state.removing = '';
        draw();
        setChildren(notice, errorBox(error));
      }
    };
    const remove = async (level) => {
      const sure = await dialog.confirm(steam ? 'Remove "' + (level.title || level.name) + '" from Pistol Whip?\n\nClose the game first if it is running. Scores for this level kept by the game may be lost.'
        : 'Remove "' + (level.title || level.name) + '" from the headset?\n\nPistol Whip is closed first. Scores for this level kept by the game may be lost.',
        { title: 'Remove level', kind: 'warning' });
      if (sure) await removing(level.location + ':' + level.name, async () => {
        state.orphans = await invoke('remove_installed', Object.assign({ name: level.name, location: level.location }, where));
      });
    };
    const removeLacking = async (lacking) => {
      const sure = await dialog.confirm('Remove from the headset?\n\n' + lacking.map((level) => level.title || level.name).join('\n') + '\n\nPistol Whip is closed first. Scores for these levels kept by the game may be lost.',
        { title: 'Remove levels', kind: 'warning' });
      if (sure) await removing('needs-pack', async () => {
        for (const level of lacking) await invoke('remove_installed', Object.assign({ name: level.name, location: level.location }, where));
        state.orphans = null;
      });
    };
    const removeOlder = async (level, count) => {
      const names = levels.filter((other) => other.older && other.stem === level.stem).map((other) => other.name);
      const sure = await dialog.confirm('Remove ' + (count === 1 ? 'the older copy' : 'the ' + count + ' older copies') + ' of "' + (level.title || level.name) + '" from the headset?\n\n'
        + names.join('\n') + '\n\n"' + level.name + '" stays. Pistol Whip is closed first.', { title: 'Remove older versions', kind: 'warning' });
      if (sure) await removing('older:' + level.stem, () => invoke('remove_older', Object.assign({ stem: level.stem }, where)));
    };
    return draw();
  }

  // Build the game file again with only the enemy packs the levels on the headset need. A job like patching.
  function syncPacks(then) {
    const job = begin('packs_sync', null, { onDone: async () => { state.modkit = null; await loadGame(); if (then) await then(); renderPacksPanel(); } });
    if (job) startJob('packs_sync', {}, job);
    return job;
  }

  // ---------------------------------------------------------------- My levels
  //
  // Levels the person built (the ZIP the builder writes, with their song in it), kept by the app on this computer
  // (core/src/mine.rs). Added with the button, or handed over by an assistant through `tools/add_to_app.py`, whose
  // files the backend imports whenever `my_levels` is read. Installed with the same checks and the same questions
  // as a library level. Every title, artist and message here comes from a file: h() puts it on the page as text.

  const HAND_OFF = 'python3 tools/add_to_app.py "local-scenes/Song - World.zip"';

  // Where the backend's `installed` and `remove_installed` look on the game in use.
  function mineWhere() {
    return onSteam() ? { serial: '', target: 'steam' } : { serial: state.serial };
  }

  // Read My levels (the backend imports the hand-off folder first). `reason`: "open" (the page), "launch", "focus"
  // (the window came back: throttled), or "after" (something here changed). Never two reads at once.
  async function loadMine(reason) {
    const mine = state.mine;
    if (!View.mineRefreshDue(reason, Date.now(), mine.last, mine.loading)) return undefined;
    mine.loading = true;
    mine.last = Date.now();
    if (state.page === 'mine' && !mine.levels) renderMine();
    let found = null;
    try {
      found = await invoke('my_levels');
      mine.error = null;
    } catch (error) {
      mine.error = error;
    }
    mine.loading = false;
    if (found) {
      mine.levels = found.levels || [];
      mine.rejected = found.rejected || [];
      const news = View.importAnnouncements(found.imported);
      if (news.length) {
        mine.announce = news;
        if (state.page !== 'mine') mine.news = true;
      }
      markMineTab();
    }
    if (state.page === 'mine') renderMine();
    return undefined;
  }

  // The tab says there is something new on the page until the page is opened.
  function markMineTab() {
    const tab = document.getElementById('tab-mine');
    if (!tab) return;
    const news = !!state.mine.news;
    tab.classList.toggle('news', news);
    if (news) tab.setAttribute('aria-label', 'My levels (new levels added)');
    else if (tab.removeAttribute) tab.removeAttribute('aria-label');
  }

  function openMine() {
    state.mine.news = false;
    markMineTab();
    loadInstalledVersions();
    renderMine();
    return loadMine('open');
  }

  async function addMine() {
    const mine = state.mine;
    if (mine.adding) return;
    const picked = await dialog.open({ multiple: false, title: 'Choose the level you built', filters: [{ name: 'Level', extensions: ['zip'] }] });
    if (!picked) return;
    mine.adding = true;
    mine.added = null;
    mine.restored = '';
    mine.addError = null;
    renderMine();
    try {
      const added = await invoke('my_level_add', { path: picked });
      mine.added = { outcome: added.outcome, title: (added.entry && added.entry.title) || '' };
    } catch (error) {
      mine.addError = error;
    }
    mine.adding = false;
    renderMine();
    await loadMine('after');
  }

  // Install (or reinstall) a level of one's own: one job, with its steps and Cancel, and the library's questions.
  function installMine(entry, extra) {
    const options = Object.assign({ replace_existing: false, allow_rebuild: false }, extra || {});
    const context = { mine: entry.id, level: { title: entry.title } };
    const job = begin('install_mine', context, { options });
    if (!job) return null;
    job.errorActions = (error) => {
      if (error.code === 'needs_setup' || error.code === 'needs_kit_update') {
        return h('div', { class: 'row' }, button(error.code === 'needs_setup' ? 'Set up Gunkata on your game' : 'Update Gunkata on your game', () => go('setup'), 'action'));
      }
      if (error.code === 'game_running') return h('div', { class: 'row' }, button('Close Pistol Whip and try again', () => installMine(entry, options), 'action'));
      if (error.code === 'already_installed') return h('div', { class: 'row' }, button('Replace', () => installMine(entry, Object.assign({}, options, { replace_existing: true })), 'action'));
      if (error.code === 'needs_pack_rebuild') {
        return h('div', { class: 'row', id: 'pack-rebuild' },
          button(onSteam() ? 'Add them and install the level' : 'Rebuild my game file and send the level', () => installMine(entry, Object.assign({}, options, { allow_rebuild: true })), 'action'),
          button('Not now', dismissJob));
      }
      return null;
    };
    const steam = onSteam();
    return startJob('install_mine', { request: { slug: entry.id, replace_existing: options.replace_existing, allow_rebuild: options.allow_rebuild,
      serial: steam ? '' : state.serial, target: steam ? 'steam' : '' } }, job);
  }

  async function removeMineFromGame(entry) {
    const mine = state.mine;
    const steam = onSteam();
    const copies = View.mineCopies(entry, installedNow());
    if (!copies.length || mine.removing) return;
    const sure = await dialog.confirm(steam ? 'Remove "' + entry.title + '" from Pistol Whip?\n\nClose the game first if it is running. Scores for this level kept by the game may be lost. It stays in My levels.'
      : 'Remove "' + entry.title + '" from the headset?\n\nPistol Whip is closed first. Scores for this level kept by the game may be lost. It stays in My levels.',
    { title: 'Remove level', kind: 'warning' });
    if (!sure) return;
    mine.removing = 'game:' + entry.id;
    mine.notice = null;
    renderMine();
    try {
      let orphans = [];
      for (const copy of copies) orphans = await invoke('remove_installed', Object.assign({ name: copy.name, location: copy.location }, mineWhere())) || orphans;
      mine.orphans = orphans;
    } catch (error) {
      mine.notice = error;
    }
    mine.removing = '';
    await loadInstalledVersions(true);
    renderMine();
  }

  async function forgetMine(entry) {
    const mine = state.mine;
    if (mine.removing) return;
    const where = onSteam() ? 'in Pistol Whip' : 'on your headset';
    const sure = await dialog.confirm('Remove "' + entry.title + '" from My levels?\n\nOnly the app’s copy is deleted. The ZIP you built stays where it is, and a copy ' + where
      + ' stays too (remove it from there first if you want it gone).', { title: 'Remove from My levels', kind: 'warning' });
    if (!sure) return;
    mine.removing = 'mine:' + entry.id;
    mine.notice = null;
    renderMine();
    try {
      await invoke('my_level_remove', { id: entry.id });
      mine.levels = (mine.levels || []).filter((other) => other.id !== entry.id);
    } catch (error) {
      mine.notice = error;
    }
    mine.removing = '';
    renderMine();
    await loadMine('after');
  }

  async function dismissRejected(name) {
    try { await invoke('my_levels_dismiss', { name: name == null ? null : name }); } catch (error) { state.mine.notice = error; }
    state.mine.rejected = name == null ? [] : state.mine.rejected.filter((item) => item.name !== name);
    renderMine();
  }

  // "Restore previous build": the app swaps the build it holds with the one it kept (pressing again swaps back).
  // Nothing on the headset or in the game changes; the entry's install state follows the build it now holds.
  async function restoreMine(id) {
    const mine = state.mine;
    if (mine.restoring) return;
    const entry = (mine.levels || []).find((other) => other.id === id);
    mine.restoring = id;
    mine.restored = '';
    mine.notice = null;
    renderMine();
    try {
      const now = await invoke('my_level_restore', { id });
      mine.restored = View.restoredText((now && now.title) || (entry && entry.title) || '');
      mine.announce = mine.announce.filter((item) => item.id !== id);
    } catch (error) {
      mine.notice = error;
    }
    mine.restoring = '';
    await loadMine('after');
    renderMine();
  }

  // "Submit this level": the Submit page, with the app's copy of the level already chosen.
  function submitMine(entry) {
    go('submit');
    return useLevelZip(entry.zip_path);
  }

  // A level's cover, read when the entry is drawn; the title on a plain ground when it has none.
  function mineCover(entry) {
    if (!entry.has_cover) return h('div', { class: 'poster empty' }, h('span', { class: 'poster-title', 'aria-hidden': 'true' }, entry.title || ''));
    const key = 'mine:' + entry.id + ':' + entry.sha256;
    const node = h('img', { alt: 'Cover of ' + entry.title, decoding: 'async' });
    // Asked once per build, however often the page is drawn while the answer is on its way.
    if (!state.images.has(key)) state.images.set(key, invoke('my_level_cover', { id: entry.id }).catch(() => ''));
    Promise.resolve(state.images.get(key)).then((url) => { if (url) node.src = url; });
    return h('div', { class: 'poster' }, node);
  }

  // The job of this entry, while it runs or after it ended: its steps, the bar, Cancel, and what it came to.
  function minePanel(entry) {
    const job = state.job;
    if (!job || job.kind !== 'install_mine' || !job.context || job.context.mine !== entry.id) return null;
    return h('div', { class: 'panel', 'aria-live': 'polite', id: 'mine-job' },
      job.steps.length ? stepList(job) : null, ...progressParts(job, { stage: 'mine-stage' }), ...outcomeParts(job));
  }

  function mineEntry(entry) {
    const mine = state.mine;
    const steam = onSteam();
    const place = View.minePlace(steam, state.serial);
    const stateName = View.mineState(entry, installedNow(), place);
    const said = View.mineStateText(stateName, steam);
    const actions = View.mineActions(entry, stateName, steam);
    const kind = View.mineKind(entry);
    const packs = View.ownPacks(entry);
    const working = busy() && state.job.kind === 'install_mine' && state.job.context && state.job.context.mine === entry.id;
    const blocked = busy() || !gameThere() || packsOff(entry) || !!mine.removing;
    return h('div', { class: 'panel mine-entry', 'data-id': entry.id },
      h('div', { class: 'mine-level' }, mineCover(entry),
        h('div', { class: 'mine-body' },
          h('h3', { class: 'mine-title' }, entry.title),
          h('p', { class: 'muted' }, [entry.artist, entry.seconds ? View.clock(entry.seconds) : ''].filter(Boolean).join(' · ')),
          h('p', null, h('span', { class: 'tag good' }, 'Built by you'), h('span', { class: 'tag ' + (entry.kind === 'stock' ? 'theme' : 'kit') }, kind.label)),
          h('p', { class: 'small muted mine-kind' }, kind.line),
          packs.length ? h('p', { class: 'small mine-packs' }, 'Its own enemies: ' + packs.map((pack) => View.packLine(pack)).join(', ') + '.') : null,
          h('p', { class: 'mine-state' }, h('span', { class: 'status ' + said.kind }, said.word), ' ', h('span', { class: 'small muted' }, said.detail)),
          h('p', { class: 'small muted mine-dates' }, View.mineDates(entry)),
          entry.has_previous ? h('p', { class: 'small mine-previous' }, View.previousLine(entry)) : null,
          h('div', { class: 'row' },
            button(working ? 'Working…' : actions.install, () => installMine(entry, { replace_existing: actions.replace }), stateName === 'current' ? 'plain' : 'action', blocked),
            actions.remove ? button(mine.removing === 'game:' + entry.id ? 'Removing…' : actions.remove, () => removeMineFromGame(entry), 'plain', busy() || !!mine.removing) : null,
            entry.has_previous ? button(mine.restoring === entry.id ? 'Restoring…' : 'Restore previous build', () => restoreMine(entry.id), 'plain', busy() || !!mine.restoring || !!mine.removing) : null,
            actions.submit ? button('Submit this level', () => submitMine(entry), 'plain', busy()) : null,
            button(mine.removing === 'mine:' + entry.id ? 'Removing…' : 'Remove from My levels', () => forgetMine(entry), 'danger', working || !!mine.removing)))),
      minePanel(entry));
  }

  function renderMine() {
    const root = page('mine');
    if (!root) return;
    const mine = state.mine;
    const steam = onSteam();
    const levels = mine.levels;
    const device = headset();
    const orphans = mine.orphans || [];
    // A job of this page whose level is no longer listed: its panel stays on the page, at the top.
    const job = state.job;
    const lost = job && job.kind === 'install_mine' && job.context && !(levels || []).some((entry) => entry.id === job.context.mine)
      ? h('div', { class: 'panel', 'aria-live': 'polite', id: 'mine-job' }, job.steps.length ? stepList(job) : null, ...progressParts(job, { stage: 'mine-stage' }), ...outcomeParts(job)) : null;
    const added = mine.added ? View.addOutcomeText(mine.added.outcome, mine.added.title) : null;
    setChildren(root,
      h('div', { class: 'row spread' }, h('h2', null, 'My levels'),
        button(mine.adding ? 'Adding…' : 'Add a level I built…', addMine, 'action', mine.adding)),
      h('p', { class: 'lead' }, 'Levels you built yourself, ready to install like the library’s.'),
      h('p', { class: 'small muted', id: 'mine-private' }, 'A level you built has your song in it. Gunkata never uploads it or sends it to anyone: it goes only to the headset or game you install it on.'),
      mine.announce.length ? h('div', { class: 'panel success', id: 'mine-announce', role: 'status' },
        mine.announce.map((item) => {
          const entry = (levels || []).find((other) => other.id === item.id);
          const untouched = item.outcome === 'updated' ? View.untouchedLine(View.mineState(entry, installedNow(), View.minePlace(steam, state.serial)), steam) : '';
          return h('div', { class: 'mine-news' }, h('p', null, h('strong', null, item.text), untouched ? ' ' + untouched : ''),
            item.outcome === 'updated' && entry && entry.has_previous ? h('div', { class: 'row' },
              button(mine.restoring === entry.id ? 'Restoring…' : 'Restore previous build', () => restoreMine(entry.id), 'plain', busy() || !!mine.restoring)) : null);
        }),
        h('div', { class: 'row' }, button('OK', () => { mine.announce = []; renderMine(); }))) : null,
      added ? h('div', { class: 'panel success', id: 'mine-added', role: 'status' }, h('p', null, h('strong', null, added.line))) : null,
      mine.restored ? h('div', { class: 'panel success', id: 'mine-restored', role: 'status' }, h('p', null, h('strong', null, mine.restored))) : null,
      mine.addError ? h('div', { id: 'mine-add-error' }, errorBox(mine.addError)) : null,
      mine.notice ? errorBox(mine.notice) : null,
      mine.error ? errorBox(mine.error, h('div', { class: 'row' }, button('Try again', () => loadMine('after'), 'action', mine.loading))) : null,
      (mine.rejected || []).length ? h('div', { class: 'panel error', id: 'mine-rejected' },
        h('p', null, h('strong', null, mine.rejected.length === 1 ? 'A level handed to the app could not be added.' : mine.rejected.length + ' levels handed to the app could not be added.')),
        h('ul', null, mine.rejected.map((item) => h('li', { class: 'mine-rejected' },
          h('div', null, h('span', { class: 'mono' }, item.name)),
          h('div', null, item.message), item.hint ? h('div', { class: 'small muted' }, item.hint) : null,
          h('div', { class: 'row' }, button('Dismiss', () => dismissRejected(item.name)))))),
        mine.rejected.length > 1 ? h('div', { class: 'row' }, button('Dismiss all', () => dismissRejected(null))) : null) : null,
      orphans.length ? h('div', { class: 'panel', id: 'mine-orphans' },
        h('p', null, h('strong', null, 'The level is removed. Its enemies are still in your game: ' + orphans.map((pack) => View.packLine(pack)).join(', ') + '.')),
        h('p', null, 'No level ' + (steam ? 'in your game' : 'on the headset') + ' needs them now. Keeping them costs nothing and makes installing the level again quick. To take them out, ' + (steam ? View.REBUILD_TIME_STEAM : View.REBUILD_TIME)),
        h('div', { class: 'row' }, button('Keep them', () => { mine.orphans = null; renderMine(); }, 'action', busy()),
          button('Take them out of my game', () => { mine.orphans = null; syncPacks(); renderMine(); }, 'plain', busy()))) : null,
      jobPanel('packs_sync'),
      lost,
      steam ? steamBlock() : ownershipBox(),
      steam ? (steamFound() ? null : h('p', { id: 'mine-where' }, 'Pistol Whip on Steam was not found. ', button('Open Setup', () => go('setup'))))
        : !steamOffered() || target() ? (device ? h('p', { class: 'small muted', id: 'mine-where' }, 'Installs go to ' + (device.model || device.serial) + '.')
          : h('p', { id: 'mine-where' }, 'No headset is selected. ', button('Open the Device page', () => go('device'))))
        : h('p', { id: 'mine-where' }, 'Choose where you play first. ', button('Open Setup', () => go('setup'), 'action')),
      !levels ? h('p', { 'aria-live': 'polite', id: 'mine-loading' }, mine.loading ? 'Reading your levels…' : '')
        : levels.length ? h('div', { id: 'mine-list' }, levels.map(mineEntry))
        : h('div', { class: 'panel', id: 'mine-empty' }, h('p', { class: 'muted' }, 'No levels yet. Add the ZIP your assistant built, or hand it over from a terminal as below.')),
      h('h3', null, 'From an assistant or a terminal'),
      h('p', null, 'Your assistant can hand a level it built to the app with one command, run in the Gunkata repository:'),
      h('p', { class: 'mono', id: 'mine-command' }, HAND_OFF),
      h('p', { class: 'small muted' }, 'The level then appears here, the next time this window is opened or comes to the front.'));
    renderActivity();
  }

  // ---------------------------------------------------------------- Make a level

  async function copyText(text) {
    try {
      await window.navigator.clipboard.writeText(text);
      return true;
    } catch (error) {
      // No clipboard access in this window: select the text so the usual shortcut copies it.
      const box = document.getElementById('make-prompt');
      if (box && box.select) box.select();
      return false;
    }
  }

  // How a level is made: with the person's own coding assistant and the repository. The app only receives the result.
  function renderMake() {
    const root = page('make');
    const about = state.overview || {};
    const make = state.make;
    const prompt = () => View.starterPrompt({ repository: about.repository_url, song: make.song, theme: make.theme, headset: !!headset() });
    const box = h('textarea', { id: 'make-prompt', rows: '5', readonly: true, spellcheck: 'false', 'aria-label': 'Starter prompt' });
    box.value = prompt();
    const copied = h('span', { class: 'small', id: 'make-copied', 'aria-live': 'polite' }, '');
    const field = (key, label, placeholder) => {
      const input = h('input', { type: 'text', id: 'make-' + key, placeholder, spellcheck: 'false' });
      input.value = make[key];
      input.addEventListener('input', () => { make[key] = input.value; box.value = prompt(); copied.textContent = ''; });
      return [h('label', { for: 'make-' + key }, label), input];
    };
    setChildren(root, 
      h('h2', null, 'Make a level'),
      h('p', { class: 'lead' }, 'Levels are built from code by an AI coding assistant working in the Gunkata repository. You say which song and what world; it charts, builds, checks and sends the level to your headset, and you tell it how it played.'),
      h('h3', null, 'What you need'),
      h('ul', { id: 'make-needs' },
        h('li', null, 'Your own AI coding assistant that can run commands on this computer, such as Claude Code or Codex.'),
        h('li', null, 'The Gunkata repository (the assistant clones it).'),
        h('li', null, 'A song as a file on this computer, and a link to where that exact recording can be found.'),
        h('li', null, 'Your headset, set up as on the Setup page, to test on. Only a run in the headset shows whether a level plays well.')),
      h('h3', null, 'Steps'),
      h('ol', { id: 'make-steps' },
        h('li', null, 'Finish the Setup page, so your game has Gunkata on it.'),
        h('li', null, 'Fill in the two fields below and copy the starter prompt.'),
        h('li', null, 'Open your assistant in an empty folder and paste the prompt.'),
        h('li', null, 'Play what it sends to your headset and tell it what to change. Repeat until you like it.')),
      h('div', { class: 'row' }, about.repository_url ? button('Open the repository', () => openUrl(about.repository_url), 'action') : null),
      h('h3', null, 'Starter prompt'),
      ...field('song', 'Your song', 'A path such as ~/Music/song.mp3, or a link'),
      ...field('theme', 'The world', 'For example: a neon city chase at night'),
      h('p', null, ''),
      box,
      h('div', { class: 'row' }, button('Copy the prompt', async () => {
        copied.textContent = (await copyText(box.value)) ? 'Copied. Paste it into your assistant.' : 'Select the text above and copy it.';
      }, 'action'), copied),
      h('p', { class: 'small muted' }, 'The prompt says your headset is ' + (headset() ? 'connected' : 'not connected') + ', as the app sees it now.'),
      h('h3', null, 'What happens next'),
      h('p', { id: 'make-next' }, 'The assistant listens to the song, drafts a chart and a world, builds the level, runs the repository’s checks, sends it to your headset, then asks how it played.'),
      h('h3', null, 'When you are happy'),
      h('p', null, 'Offer it to the library: ', button('Submit it here', () => go('submit'), 'action')),
      h('p', { class: 'small muted', id: 'make-kit' }, 'Your level can have enemies of its own: ask your assistant to make them as a pack (docs/packs.md in the repository). They travel with the level, and the app adds them to a player’s game when the level is installed. Only something a pack cannot carry (a new mechanism, player guns, sounds) needs a pull request on the Gunkata repository.'),
      state.linkError ? errorBox(state.linkError) : null);
  }

  // ---------------------------------------------------------------- Submit a level

  function emptyDraft() {
    return { level_zip: '', source_url: '', start_offset_hint: null, backup_urls: '', release_note: '', song_title: '', artist: '', mapper: '', description: '', tags: '',
      level_version: '1.0.0', include_audio: false, licence: '', licence_note: '', kit_pull_request: '' };
  }

  async function chooseLevelZip() {
    const picked = await dialog.open({ multiple: false, title: 'Choose the built level', filters: [{ name: 'Level', extensions: ['zip'] }] });
    if (!picked) return;
    await useLevelZip(picked);
  }

  // Read the chosen level for the form: from the file dialog, or a level of one's own ("Submit this level" on My levels).
  async function useLevelZip(picked) {
    if (!picked) return;
    const form = state.submit;
    form.result = null;
    form.error = null;
    form.reading = true;
    renderSubmit();
    try {
      const found = await invoke('submit_describe', { level: picked });
      // The builder writes its own name as the level file's mapper. That is not the person's name, so it is not offered as theirs.
      const builder = ['Gunkata', 'WhipFit'].includes(found.mapper);
      form.draft = Object.assign(emptyDraft(), form.draft || {}, { level_zip: picked, song_title: found.song_title, artist: found.artist,
        mapper: builder ? '' : found.mapper, description: found.description });
      form.title = found.title;
      form.seconds = found.seconds;
      form.requires = found.requires || [];
      form.packs = (found.packs || []).filter((pack) => !pack.builtin);
      form.packsFound = found.packs_found !== false;
      form.packsDir = found.packs_dir || '';
      form.needsKitChange = !!found.needs_kit_change;
      if (!form.needsKitChange) form.draft.kit_pull_request = '';
    } catch (error) {
      // Not a level the library takes (a stock-game level, for one): the reason is shown and nothing is kept of it.
      form.error = error;
      form.draft = Object.assign(emptyDraft(), form.draft || {}, { level_zip: '' });
      form.title = '';
    }
    form.reading = false;
    renderSubmit();
  }

  // Pack and check: a job, with its stages, and Cancel. The result or the reason it failed lands on the form.
  function prepareSubmission() {
    const form = state.submit;
    if (!String(form.draft.mapper || '').trim()) {
      form.result = null;
      form.error = { code: 'no_mapper', message: 'Say who made this level.', hint: 'Type the name to credit under “Mapper (you)”. It is shown with the level in the library.' };
      renderSubmit();
      return;
    }
    const kit = String(form.draft.kit_pull_request || '').trim();
    if (kit && !View.isPullRequestLink(kit)) {
      form.result = null;
      form.error = { code: 'bad_kit_pull_request', message: 'The kit pull request link is not the address of a pull request.', hint: 'It looks like https://github.com/GunkataMod/gunkata/pull/12. Or leave the field empty.' };
      renderSubmit();
      return;
    }
    const draft = Object.assign({}, form.draft, { kit_pull_request: kit, tags: View.splitTags(form.draft.tags), backup_urls: View.splitLines(form.draft.backup_urls),
      start_offset_hint: form.draft.start_offset_hint === '' || form.draft.start_offset_hint == null ? null : Number(form.draft.start_offset_hint) });
    const job = begin('submit', null, { onDone: (result) => { form.result = result; }, onFail: (error) => { form.error = error; } });
    if (!job) return;
    form.result = null;
    form.error = null;
    startJob('submit', { draft }, job);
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
    const working = busy() && state.job.kind === 'submit';
    const parts = [h('h2', null, 'Submit a level'),
      h('p', { class: 'lead' }, 'Offer a level you built to the public library. The library takes Gunkata levels only: ones that use the enemies, colours or obstacles Gunkata adds to the game. The app packs it without the song and without anything of the game’s, checks it, and makes one file. You then attach that file to a submission on the library’s page. The maintainer plays every submission on a headset before it is added.'),
      h('div', { class: 'panel', id: 'submit-make' }, h('p', null, h('strong', null, 'No level yet?'), ' A level is a ZIP that your AI coding assistant builds in the Gunkata repository. ',
        button('How to make a level', () => go('make')))),
      h('h3', null, '1. The level'),
      h('div', { class: 'row' }, button(form.reading ? 'Reading the level…' : draft.level_zip ? 'Choose another level…' : 'Choose the built level (.zip)…', chooseLevelZip, draft.level_zip ? 'plain' : 'action', busy() || form.reading),
        h('span', { class: 'mono muted' }, draft.level_zip)),
      form.title ? h('p', { id: 'submit-level' }, h('strong', null, form.title), ' · ' + View.clock(form.seconds)
        + ((form.requires || []).length ? ' · uses ' + form.requires.map(View.featureName).join(', ') : '')) : null,
      form.title && (form.packs || []).length ? h('p', { id: 'submit-packs' }, 'It brings its own enemies: ' + form.packs.map((pack) => View.packLine(pack)).join(', ')
        + '. They are packed and checked with the level; nothing else is needed for them.') : null,
      form.title && (form.packs || []).length && !form.packsFound ? h('div', { class: 'panel error', id: 'submit-packs-missing' },
        h('p', null, h('strong', null, 'The level’s enemy pack is not beside the ZIP.')),
        h('p', null, 'The builder writes it next to the level, in the folder ', h('span', { class: 'mono' }, form.packsDir), '. Keep the two together (or build the level again), then choose the ZIP again.')) : null];
    if (draft.level_zip) {
      parts.push(h('h3', null, '2. About it'),
        ...input('source_url', 'Link to the recording', 'Where the exact recording you charted to can be found, normally its YouTube page. Players’ copies of the app fetch the song from it. Required.', { placeholder: 'https://' }),
        ...input('start_offset_hint', 'Seconds into that recording where your audio starts (optional)', 'Leave empty when your audio starts where the linked one does.', { type: 'number', step: '0.1' }),
        ...input('backup_urls', 'Backup links (optional)', 'Other uploads of the same recording, one per line, up to five. A video can be blocked in some countries: players whose first link does not play are given these, in order, and the app uses one only when it sounds exactly like your recording. A number after a space says where the music starts in that upload.', { rows: '3', placeholder: 'https://' }),
        ...input('release_note', 'Which release (optional)', 'A few words that tell players which version of the song to look for: an album, a year, “radio edit”.'),
        ...input('song_title', 'Song'), ...input('artist', 'Artist'), ...input('mapper', 'Mapper (you)', null, { placeholder: 'The name to credit' }),
        ...input('level_version', 'Version of the level', 'Three numbers. 1.0.0 for a new level; raise it when you submit a revision of one that is already in the library.', { placeholder: '1.0.0' }),
        ...input('description', 'Description', 'A sentence or two about the level.', { rows: '3' }),
        ...input('tags', 'World or theme tags', 'Short words, separated by commas. For example: neon, city, chase.'),
        // Enemies and colours travel with the level as packs. Only a level that needs something packs cannot carry (a new
        // mechanism, a player gun, sounds) needs a change to the kit itself, and only then is its link asked for.
        ...(form.needsKitChange ? input('kit_pull_request', 'Kit pull request link', 'Your level uses something that is not in Gunkata and that a pack cannot carry (' + View.levelNeeds({ requires: form.requires, packs: form.packs }).filter((feature) => !((state.modkit && state.modkit.kit_features) || []).includes(feature)).map(View.featureName).join(', ') + '). Open a pull request on the Gunkata repository with the change to the mod kit (your assistant can do this for you) and put its link here. The level is added to the library after that change is released.', { placeholder: 'https://github.com/GunkataMod/gunkata/pull/…' }) : []),
        h('h3', null, '3. The audio'),
        h('p', null, 'Levels are shared without their song. Include the audio only if it is yours to share.'),
        h('label', { class: 'inline', for: 'submit-include' }, include, ' Include the audio: I have the right to share it'),
        draft.include_audio ? h('div', { class: 'panel' }, h('label', { for: 'submit-licence' }, 'Why you may share it'), licence,
          ...input('licence_note', 'In your own words', 'For example: “I wrote and recorded this piece myself.” This is shown with the level.', { rows: '2' }),
          h('p', { class: 'small muted' }, 'The audio is stored at no more than 192 kbit/s. If the song is someone else’s and you have no permission, leave this off.')) : null,
        h('h3', null, '4. Check and make the file'),
        h('div', { class: 'row' }, button(working ? 'Working…' : 'Check the level and make the submission file', prepareSubmission, 'action', busy())),
        busy() && !working ? h('p', { class: 'small muted' }, 'This can start when what is running now has finished (its progress is at the top of the window).') : null,
        working || (state.job && state.job.kind === 'submit' && state.job.note) ? jobPanel('submit') : null);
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
        h('p', null, h('strong', null, 'It passed every check.'), ' The submission file is ready, in your Downloads folder:'),
        h('p', { class: 'mono' }, result.file),
        h('ol', null, h('li', null, 'Open the submission page. It is a form on GitHub, already filled in. You need a free GitHub account, signed in in your browser.'),
          h('li', null, 'Press “Show the file” here (it is in your Downloads folder), and drag the file into the box named “Submission file” near the bottom of the form. Or click the bar under that box (“Paste, drop, or click to add files”) and choose it. Wait until a line ending in .gunkata-submission.zip) appears in the box.'),
          h('li', null, 'Tick the four boxes and press “Create”.'),
          h('li', null, 'Within a minute or two an automatic check comments on your submission. Then the maintainer plays the level on a headset; GitHub emails you the answer.')),
        h('p', { id: 'submit-review' }, 'Submissions are reviewed by hand: each one is played before it is accepted. This can take up to five days. You will get a reply on your submission either way.'),
        h('div', { class: 'row' }, button('Open submission page', () => openUrl(result.issue_url), 'action'),
          button('Show the file', () => invoke('reveal', { path: result.file }).catch((error) => { form.error = error; renderSubmit(); }))),
        h('p', { class: 'small muted' }, 'The app sends nothing itself and has no access to your GitHub account.')));
    }
    if (state.linkError) parts.push(errorBox(state.linkError));
    setChildren(root, ...parts.filter(Boolean));
    renderActivity();
  }

  // ---------------------------------------------------------------- Maintainer (hidden unless switched on in Settings)
  //
  // The library's open submissions, read from GitHub as its automatic check left them (core/src/intake.rs). The
  // maintainer installs one as a test level, plays it, and accepts or rejects it. Every title, login, reason and
  // line of the bot's text is a stranger's: it is only ever put on the page as text (h() makes text nodes).

  const POLL_MS = 20000;
  const POLL_LIMIT_MS = 600000;

  // A submission as the install reads it: its review folder and level (only once its file is fetched).
  function reviewOf(sub) {
    const fetched = sub.fetched;
    return { issue: sub.issue, sub, folder: fetched ? fetched.folder : null, name: fetched ? String(fetched.folder).split(/[\\/]/).filter(Boolean).pop() : '',
      level: fetched ? fetched.level : null };
  }

  function reviewByFolder(folder) {
    const sub = (state.reviews || []).find((item) => item.fetched && item.fetched.folder === folder);
    return sub ? reviewOf(sub) : null;
  }

  async function loadMaintainer() {
    state.reviewLoading = true;
    if (!state.reviews) setChildren(page('maintainer'), h('h2', null, 'Maintainer'), h('p', { class: 'lead' }, 'Reading the submissions on GitHub…'));
    else renderMaintainer();
    try {
      const queue = await invoke('review_queue');
      state.reviews = queue.items;
      state.reviewSession = queue.session;
      state.reviewError = null;
      if (state.review) {
        const again = state.reviews.find((item) => item.issue === state.review.issue);
        state.review = again ? reviewOf(again) : state.review.sub.decided ? state.review : null;
      }
    } catch (error) {
      state.reviewError = error;
      try { state.reviewSession = await invoke('review_session'); } catch (ignored) { /* the error above says enough */ }
    }
    state.reviewLoading = false;
    if (state.page === 'maintainer') renderMaintainer();
  }

  // What this session holds, without asking GitHub: after a test install, and while a reply is awaited.
  async function refreshReviewSession() {
    try { state.reviewSession = await invoke('review_session'); } catch (error) { return; }
    if (state.page === 'maintainer') renderMaintainer();
  }

  function reviewWork(issue, what) {
    return state.reviewWork && state.reviewWork.issue === issue && (!what || state.reviewWork.what === what) ? state.reviewWork : null;
  }

  // "Install as test level": fetch the checked file when it is not here yet, then the ordinary send.
  async function installForReview(sub) {
    if (busy() || reviewWork(sub.issue, 'fetch')) return;
    state.linkError = null;
    if (!sub.fetched) {
      state.review = reviewOf(sub);
      state.reviewWork = { issue: sub.issue, what: 'fetch' };
      renderMaintainer();
      try {
        sub.fetched = await invoke('review_fetch', { issue: sub.issue });
        state.reviewWork = null;
      } catch (error) {
        state.reviewWork = { issue: sub.issue, what: 'fetch', error };
        return renderMaintainer();
      }
    }
    state.review = reviewOf(sub);
    if (state.page !== 'maintainer') return undefined;
    renderMaintainer();
    return send(contextOf(state.review.level, state.review));
  }

  // "Look at it first": the file only, to see its pictures.
  async function fetchForReview(sub) {
    state.review = reviewOf(sub);
    state.reviewWork = { issue: sub.issue, what: 'fetch' };
    renderMaintainer();
    try {
      sub.fetched = await invoke('review_fetch', { issue: sub.issue });
      state.reviewWork = null;
      state.review = reviewOf(sub);
    } catch (error) {
      state.reviewWork = { issue: sub.issue, what: 'fetch', error };
    }
    renderMaintainer();
  }

  async function useGh(enable) {
    state.reviewWork = { issue: 0, what: 'gh' };
    renderMaintainer();
    try {
      state.reviewSession = await invoke('review_use_gh', { enable });
      state.reviewWork = null;
    } catch (error) {
      state.reviewWork = { issue: 0, what: 'gh', error };
    }
    renderMaintainer();
  }

  // The test level of a submission on the headset or the Steam game: found by the name the install gives it.
  async function removeTestLevel(review) {
    const where = onSteam() ? { serial: '', target: 'steam' } : { serial: state.serial };
    state.reviewWork = { issue: review.issue, what: 'remove' };
    renderMaintainer();
    try {
      const levels = await invoke('installed', where);
      const title = 'REVIEW – ' + review.level.title;
      const mine = levels.filter((level) => level.title === title || String(level.name || '').includes('review-' + review.level.slug));
      if (!mine.length) {
        state.reviewWork = { issue: review.issue, what: 'remove', note: 'No test level of it is ' + (onSteam() ? 'in Pistol Whip.' : 'on the headset.') };
        return renderMaintainer();
      }
      const sure = await dialog.confirm('Remove the test level “' + title + '” from ' + (onSteam() ? 'Pistol Whip' : 'the headset') + '?',
        { title: 'Remove test level', kind: 'warning' });
      if (!sure) { state.reviewWork = null; return renderMaintainer(); }
      for (const level of mine) await invoke('remove_installed', Object.assign({ name: level.name, location: level.location }, where));
      state.reviewWork = { issue: review.issue, what: 'remove', note: 'The test level is removed.' };
    } catch (error) {
      state.reviewWork = { issue: review.issue, what: 'remove', error };
    }
    renderMaintainer();
  }

  // Accept or Reject through the maintainer's gh: a confirmation that names the level, the submitter and whether
  // it replaces a listed level, then one line posted, then the wait for the workflow's reply.
  async function postDecision(sub, action) {
    const reason = action === 'reject' ? ((state.reviewReasons || {})[sub.issue] || '') : '';
    let line;
    try {
      line = action === 'accept' ? sub.accept_line : await invoke('review_reject_line', { reason });
    } catch (error) {
      state.reviewWork = { issue: sub.issue, what: 'post', error };
      return renderMaintainer();
    }
    const title = sub.facts.title || sub.issue_title;
    const replace = sub.group === 'replace' ? '\n\nIt REPLACES a level submitted by someone else' + (sub.facts.whose ? ' (' + sub.facts.whose + ')' : '') + '.' : '';
    const question = action === 'accept'
      ? 'Accept “' + title + '” by ' + (sub.submitter || 'unknown') + '?' + replace + '\n\nThis posts\n' + line + '\non submission #' + sub.issue + '. The library’s workflow then checks the file again, adds the level and publishes it.'
      : 'Reject “' + title + '” by ' + (sub.submitter || 'unknown') + '?\n\nThis posts\n' + line + '\non submission #' + sub.issue + '. The workflow quotes the reason and closes the submission.';
    const sure = await dialog.confirm(question, { title: action === 'accept' ? 'Accept submission' : 'Reject submission', kind: 'warning' });
    if (!sure) return undefined;
    state.reviewWork = { issue: sub.issue, what: 'post' };
    renderMaintainer();
    try {
      const posted = await invoke('review_post', { issue: sub.issue, action, reason: action === 'reject' ? reason : null });
      state.reviewWork = null;
      state.reviewReplies = Object.assign({}, state.reviewReplies, { [sub.issue]: { state: 'waiting', posted, text: '', link: '' } });
      await refreshReviewSession();
      pollReply(sub.issue);
    } catch (error) {
      state.reviewWork = { issue: sub.issue, what: 'post', error };
      await refreshReviewSession();
    }
    return renderMaintainer();
  }

  // Ask for the workflow's reply now and then, politely, and stop after ten minutes.
  function pollReply(issue, started, delay) {
    started = started || Date.now();
    clearTimeout(state.reviewPoll);
    const look = async () => {
      const pending = state.reviewSession && state.reviewSession.pending;
      const after = pending && pending.issue === issue ? pending.comment_id : 0;
      let reply;
      try { reply = await invoke('review_reply', { issue, after }); } catch (error) { reply = { state: 'waiting', text: '', link: '', error }; }
      const known = (state.reviewReplies || {})[issue] || {};
      state.reviewReplies = Object.assign({}, state.reviewReplies, { [issue]: Object.assign({}, known, reply) });
      if (reply.state !== 'waiting') {
        // Decided: the page keeps showing it with the reply, though GitHub's list will not have it any more.
        if (reply.state === 'accepted' || reply.state === 'rejected') {
          for (const sub of (state.reviews || []).concat(state.review ? [state.review.sub] : [])) if (sub.issue === issue) sub.decided = reply.state;
        }
        await refreshReviewSession();
        if (reply.state === 'accepted' || reply.state === 'rejected') loadMaintainer();
        return renderMaintainer();
      }
      if (Date.now() - started >= POLL_LIMIT_MS) {
        state.reviewReplies[issue].gaveUp = true;
        await refreshReviewSession();
        return renderMaintainer();
      }
      state.reviewPoll = setTimeout(look, POLL_MS);
      if (state.reviewPoll && state.reviewPoll.unref) state.reviewPoll.unref();
      return renderMaintainer();
    };
    if (delay === 0) return look();
    state.reviewPoll = setTimeout(look, delay || 3000);
    if (state.reviewPoll && state.reviewPoll.unref) state.reviewPoll.unref();
    return undefined;
  }

  async function copyLine(issue, line) {
    const copied = await copyText(line);
    state.reviewWork = { issue, what: 'copy', note: copied ? 'Copied. Paste it as a new comment on the submission, on its own.' : 'Select the line and copy it.' };
    renderMaintainer();
  }

  // How Accept and Reject reach GitHub: the agreed GitHub CLI, or lines to copy.
  function postingPanel() {
    const session = state.reviewSession || {};
    const account = session.account;
    const working = !!reviewWork(0, 'gh') && !reviewWork(0, 'gh').error;
    const failed = reviewWork(0, 'gh') && reviewWork(0, 'gh').error;
    let body;
    if (account && account.can_write) {
      body = [h('p', null, 'Accept and Reject are posted by your GitHub CLI, signed in as ', h('strong', null, account.login), ', who can write to ' + (session.repository || 'the library') + '.'),
        h('div', { class: 'row' }, button('Stop using it', () => useGh(false), 'plain', working))];
    } else if (account) {
      body = [h('p', null, 'Your GitHub CLI is signed in as ', h('strong', null, account.login), ', who cannot write to ' + (session.repository || 'the library') + ', so a command from that account would do nothing. The page shows each line to copy instead.'),
        h('div', { class: 'row' }, button('Stop using it', () => useGh(false), 'plain', working))];
    } else if (session.gh_found) {
      body = [h('p', null, 'The GitHub CLI (gh) is on this computer. Should the page use it to post Accept and Reject for you, and to read GitHub signed in? It runs as whichever account gh is signed in as; the app never sees or keeps your token. Until you agree, the page reads GitHub without signing in and shows each line to copy.'),
        h('div', { class: 'row' }, button(working ? 'Asking gh…' : 'Use my GitHub CLI', () => useGh(true), 'action', working))];
    } else {
      body = [h('p', null, 'The page shows each Accept and Reject line to copy and paste as a comment on the submission. With the GitHub CLI (gh) installed and signed in (“gh auth login”), it can post them for you.')];
    }
    return h('div', { class: 'panel', id: 'review-posting' }, ...body, failed ? errorBox(failed) : null);
  }

  function pendingPanel() {
    const pending = state.reviewSession && state.reviewSession.pending;
    if (!pending) return null;
    const minutes = Math.max(1, Math.ceil((pending.seconds_left || 0) / 60));
    return h('div', { class: 'panel note', id: 'review-pending', 'aria-live': 'polite' },
      h('p', null, h('strong', null, 'Waiting for the library’s reply to “' + pending.line + '” on #' + pending.issue + '.')),
      h('p', { class: 'small' }, 'Accept and Reject stay off until it comes, for at most ' + minutes + (minutes === 1 ? ' more minute' : ' more minutes') + ': GitHub keeps only one waiting command, and a second one would cancel the first.'),
      h('div', { class: 'row' }, button('Look now', () => pollReply(pending.issue, null, 0), 'plain')));
  }

  // One submission in the list.
  function reviewRow(sub) {
    const facts = View.reviewFacts(sub);
    const playable = sub.group === 'ready' || sub.group === 'replace';
    const working = reviewWork(sub.issue, 'fetch') && !reviewWork(sub.issue, 'fetch').error;
    const tested = View.reviewTested(sub, state.reviewSession);
    return h('div', { class: 'panel review-item', 'data-issue': String(sub.issue) },
      h('div', { class: 'row spread' },
        h('div', null, h('strong', null, sub.facts.title || sub.issue_title || 'Submission #' + sub.issue),
          h('div', { class: 'small muted' }, '#' + sub.issue + ' by ' + (sub.submitter || 'unknown') + (sub.filed ? ' · filed ' + View.filedText(sub.filed) : ''))),
        sub.group === 'replace' ? h('span', { class: 'status warn' }, 'Replaces someone else’s level')
          : tested ? h('span', { class: 'status ok' }, 'Played in this session') : null),
      facts.length ? h('p', { class: 'small review-facts' }, facts.join(' · ')) : null,
      sub.group === 'fixes' && sub.facts.problems.length ? h('ul', { class: 'small muted' }, sub.facts.problems.slice(0, 6).map((problem) => h('li', null, problem))) : null,
      h('div', { class: 'row' },
        playable ? button(working ? 'Getting the file…' : 'Install as test level', () => installForReview(sub), 'action', busy() || !!working || !gameThere()) : null,
        playable ? button('Open', () => { state.review = reviewOf(sub); if (!busy()) state.job = null; renderMaintainer(); }, 'plain') : null,
        sub.url ? button('Open the submission', () => openUrl(sub.url), 'plain') : null));
  }

  // The decision: the exact line, Accept (only after a test install of this file), Reject with a reason.
  function decisionPanel(sub) {
    const reply = (state.reviewReplies || {})[sub.issue];
    if (sub.decided) return h('div', { id: 'review-decision' }, h('h3', null, 'Your decision'), reply ? replyPanel(sub, reply) : null);
    if (sub.group !== 'ready' && sub.group !== 'replace') return null;
    const session = state.reviewSession || {};
    const poster = View.reviewPoster(session);
    const blocked = View.acceptBlocked(sub, session);
    const posting = reviewWork(sub.issue, 'post') && !reviewWork(sub.issue, 'post').error;
    const failure = reviewWork(sub.issue, 'post') && reviewWork(sub.issue, 'post').error;
    const copied = reviewWork(sub.issue, 'copy');
    const pending = !!session.pending;
    const reason = h('textarea', { id: 'review-reason', rows: '3', maxlength: '1000', placeholder: 'Why, in plain words: the submitter reads this.' });
    reason.value = (state.reviewReasons || {})[sub.issue] || '';
    reason.addEventListener('input', () => { state.reviewReasons = Object.assign({}, state.reviewReasons, { [sub.issue]: reason.value }); });
    const acceptButtons = poster === 'gh'
      ? [button(posting ? 'Posting…' : 'Accept', () => postDecision(sub, 'accept'), 'action', !!blocked || posting || pending)]
      : [button('Copy the line', () => copyLine(sub.issue, sub.accept_line), 'action', !!blocked), button('Open the submission', () => openUrl(sub.url), 'plain')];
    const rejectButton = poster === 'gh'
      ? button(posting ? 'Posting…' : 'Reject', () => postDecision(sub, 'reject'), 'danger', posting || pending)
      : button('Copy the reject line', async () => {
        try { await copyLine(sub.issue, await invoke('review_reject_line', { reason: reason.value })); } catch (error) { state.reviewWork = { issue: sub.issue, what: 'post', error }; renderMaintainer(); }
      }, 'plain');
    return h('div', { id: 'review-decision' },
      h('h3', null, 'Your decision'),
      h('p', null, 'After a good playtest, this line accepts it:'),
      h('p', { class: 'mono', id: 'accept-line' }, sub.accept_line),
      sub.group === 'replace' ? h('p', { class: 'small' }, h('span', { class: 'status warn' }, 'It replaces a level someone else submitted'), ' “replace” in the line says you mean that.') : null,
      h('div', { class: 'row' }, ...acceptButtons),
      blocked ? h('p', { class: 'small muted', id: 'accept-why' }, blocked) : null,
      poster !== 'gh' ? h('p', { class: 'small muted' }, 'Paste it as a new comment on the submission, with nothing before it on its first line. Only a comment from an account with write access to the library does anything.') : null,
      h('label', { for: 'review-reason' }, 'Or reject it, with the reason'),
      reason,
      h('div', { class: 'row' }, rejectButton),
      copied && copied.note ? h('p', { class: 'small', id: 'review-copied' }, copied.note) : null,
      failure ? errorBox(failure) : null,
      reply ? replyPanel(sub, reply) : null);
  }

  function replyPanel(sub, reply) {
    if (reply.state === 'waiting') {
      return h('div', { class: 'panel', id: 'review-reply', 'aria-live': 'polite' },
        h('p', null, reply.posted ? 'Posted “' + reply.posted + '”. ' : '', reply.gaveUp ? 'No reply after ten minutes. Look at the submission on GitHub.' : 'Waiting for the library’s reply…'),
        reply.gaveUp ? h('div', { class: 'row' }, button('Look again', () => pollReply(sub.issue, null, 0), 'plain'), button('Open the submission', () => openUrl(sub.url), 'plain')) : null);
    }
    const kind = reply.state === 'accepted' ? 'success' : reply.state === 'rejected' ? '' : 'error';
    const head = reply.state === 'accepted' ? 'Accepted: it is in the library.' : reply.state === 'rejected' ? 'Rejected: the submission is closed.' : 'The library did not do it:';
    return h('div', { class: 'panel ' + kind, id: 'review-reply', 'aria-live': 'polite' },
      h('p', null, h('strong', null, head)),
      h('p', { class: 'small reply-text' }, reply.text),
      h('div', { class: 'row' }, reply.link ? button('Open its page in the library', () => openUrl(reply.link), 'action') : null,
        button('Open the submission', () => openUrl(sub.url), 'plain')));
  }

  function reviewDetail(review) {
    const sub = review.sub;
    const fetching = reviewWork(sub.issue, 'fetch');
    const removing = reviewWork(sub.issue, 'remove');
    const tested = View.reviewTested(sub, state.reviewSession);
    const facts = View.reviewFacts(sub);
    const about = [
      h('h3', null, 'The submission'),
      h('p', null, 'Issue #' + sub.issue + ' by ' + (sub.submitter || 'unknown') + (sub.filed ? ', filed ' + View.filedText(sub.filed) : '') + '. ',
        sub.url ? button('Open the submission', () => openUrl(sub.url)) : null),
      sub.facts.heading ? h('p', null, h('span', { class: 'status ' + (sub.group === 'fixes' ? 'bad' : sub.group === 'waiting' ? 'warn' : 'ok') }, 'Automatic check: ' + sub.facts.heading)) : null,
      View.reviewKind(sub) ? h('p', { id: 'review-kind' }, View.reviewKind(sub) + '.') : null,
      sub.marker && sub.marker.sha256 ? h('p', { class: 'small muted mono' }, 'Checked file: sha256 ' + sub.marker.sha256) : null,
      sub.facts.problems.length ? h('div', { class: 'panel error' }, h('p', null, h('strong', null, 'What the check asks the submitter to fix:')),
        h('ul', null, sub.facts.problems.map((problem) => h('li', null, problem)))) : null];
    const testLevel = review.level ? h('div', { class: 'row', id: 'review-test-level' },
      tested ? h('span', { class: 'status ok' }, 'Installed as a test level in this session') : null,
      button(removing && !removing.error && !removing.note ? 'Removing…' : 'Remove test level', () => removeTestLevel(review), 'plain', busy() || (!!removing && !removing.error && !removing.note) || !gameThere()),
      removing && removing.note ? h('span', { class: 'small muted' }, removing.note) : null) : null;
    if (!review.level) {
      return [
        h('div', { class: 'row' }, button('← All submissions', () => { state.review = null; renderMaintainer(); })),
        h('h2', null, sub.facts.title || sub.issue_title),
        facts.length ? h('p', { class: 'muted' }, facts.join(' · ')) : null,
        sub.group === 'ready' || sub.group === 'replace' ? h('div', { class: 'row' },
          button(fetching && !fetching.error ? 'Getting the file…' : 'Install as test level', () => installForReview(sub), 'action', busy() || (!!fetching && !fetching.error) || !gameThere()),
          button('Look at it first', () => fetchForReview(sub), 'plain', !!fetching && !fetching.error)) : null,
        fetching && fetching.error ? errorBox(fetching.error) : null,
        ...about, decisionPanel(sub)];
    }
    // The submission and the decision come after the pictures and the enemies, before the song, game and workout.
    const parts = levelDetail(review.level, review).filter(Boolean);
    const song = parts.findIndex((node) => node.tagName === 'H3' && node.textContent === 'The song');
    parts.splice(song < 0 ? parts.length : song, 0, testLevel, removing && removing.error ? errorBox(removing.error) : null,
      h('p', { class: 'small muted' }, (onSteam() ? 'In Pistol Whip' : 'On the headset') + ' it is listed as “REVIEW – ' + review.level.title + '”, so it cannot be mistaken for a library level.'),
      ...about, decisionPanel(sub));
    return parts;
  }

  function renderMaintainer() {
    const root = page('maintainer');
    if (state.review) {
      setChildren(root, ...reviewDetail(state.review), pendingPanel());
      return renderActivity();
    }
    const parts = [h('div', { class: 'row spread' }, h('h2', null, 'Maintainer'), button(state.reviewLoading ? 'Refreshing…' : 'Refresh', loadMaintainer, 'plain', !!state.reviewLoading)),
      h('p', { class: 'lead' }, 'Submissions to the library on GitHub, as its automatic check left them. Install one as a test level, play it, then accept or reject it here.'),
      postingPanel(), pendingPanel()];
    if (state.reviewError) parts.push(errorBox(state.reviewError, h('div', { class: 'row' }, button('Try again', loadMaintainer, 'action'))));
    else if (state.reviews && !state.reviews.length) parts.push(h('div', { class: 'panel', id: 'review-empty' }, h('p', null, 'Nothing to review: no submission is open.')));
    else if (state.reviews) {
      for (const group of View.reviewGroups(state.reviews)) {
        if (!group.items.length) continue;
        const rows = group.items.map(reviewRow);
        if (group.id === 'fixes') {
          parts.push(h('details', { id: 'review-group-fixes' }, h('summary', null, group.title + ' (' + group.items.length + ')'),
            h('p', { class: 'small muted' }, 'The submitter has to change these; the automatic check runs again when they do. Nothing here to play or to decide.'), ...rows));
        } else {
          parts.push(h('h3', { id: 'review-group-' + group.id }, group.title + ' (' + group.items.length + ')'), ...rows);
        }
      }
    }
    setChildren(root, ...parts);
    renderActivity();
  }

  // ---------------------------------------------------------------- the welcome note and About

  // The author's note and its buttons. `onStart` is given on the welcome window only: it adds "Get started".
  function welcomeNote(onStart) {
    const about = state.overview || {};
    const hasTip = !!about.tip_url;
    return [
      ...View.welcomeParagraphs(Welcome, hasTip, steamOffered()).map((text) => h('p', null, text)),
      h('p', { class: 'signoff' }, Welcome.signoff),
      Welcome.audience ? h('p', { class: 'small muted audience' }, steamOffered() && Welcome.audienceSteam ? Welcome.audienceSteam : Welcome.audience) : null,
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
    setChildren(root, h('div', { class: 'dialog note', role: 'dialog', 'aria-modal': 'true', 'aria-labelledby': 'welcome-title' },
      h('h2', { id: 'welcome-title' }, Welcome.title), ...welcomeNote(close)));
  }

  function renderAbout() {
    const about = state.overview || {};
    setChildren(page('about'), 
      h('h2', null, 'About Gunkata'),
      h('div', { class: 'panel note', id: 'about-note' }, ...welcomeNote(null)),
      h('p', null, 'Version ' + (about.version || '')),
      h('p', { class: 'small muted', id: 'about-platforms' }, steamOffered()
        ? 'Works with Pistol Whip on a Meta Quest (over USB) and with Pistol Whip on Steam on this PC. Steam support is experimental.'
        : 'Works with Pistol Whip on a Meta Quest. Pistol Whip on Steam (PC VR) is supported in the Windows app.'),
      h('p', null, 'Gunkata is free and open source under the MIT licence. It includes third-party components under their own licences. ',
        about.licences_url ? button('Licences', () => openUrl(about.licences_url)) : null),
      h('p', { class: 'muted', id: 'about-notice' }, Welcome.notice),
      state.linkError ? errorBox(state.linkError) : null);
  }

  // ---------------------------------------------------------------- Settings

  function renderSettings() {
    loadPacks();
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
    const manual = h('input', { type: 'checkbox', id: 'setting-manual', checked: settings.song_choice === 'manual' });
    manual.addEventListener('change', () => { settings.song_choice = manual.checked ? 'manual' : ''; });
    const automatic = h('input', { type: 'checkbox', id: 'setting-auto-update', checked: settings.auto_update !== false });
    automatic.addEventListener('change', () => { settings.auto_update = automatic.checked; });
    const update = state.update || {};
    const updateNote = h('div', { id: 'update-note' });
    const checkNow = async () => {
      if (state.updateChecking) return;
      state.updateChecking = true;
      state.updateCheckError = null;
      renderSettings();
      try {
        state.update = await invoke('update_check');
        state.updateLater = '';
        renderBanner();
      } catch (error) {
        state.updateCheckError = error;
      }
      state.updateChecking = false;
      if (state.page === 'settings') renderSettings();
    };
    if (state.updateCheckError) setChildren(updateNote, errorBox(state.updateCheckError));
    const maintainer = h('input', { type: 'checkbox', id: 'setting-maintainer', checked: !!settings.maintainer });
    maintainer.addEventListener('change', () => { settings.maintainer = maintainer.checked; });
    // "Draw see-through materials solid": the game is set up again with it, so a saved change reads the game again.
    const solidBefore = !!settings.opaque_see_through;
    const solid = h('input', { type: 'checkbox', id: 'setting-opaque-see-through', checked: solidBefore });
    solid.addEventListener('change', () => { settings.opaque_see_through = solid.checked; });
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
        const solidChanged = !!settings.opaque_see_through !== solidBefore;
        setChildren(notice, h('div', { class: 'panel success' }, h('p', null, h('strong', null, 'Saved.'),
          solidChanged ? ' Set Gunkata up on your game again for the change to see-through materials to take effect.' : '')));
        if (solidChanged) {
          // The game's status now says it needs setting up again (it was built with the other choice).
          state.modkit = null;
          state.steam = null;
          if (onSteam()) loadSteam();
          else if (state.serial) loadModkit();
        }
      } catch (error) {
        setChildren(notice, errorBox(error));
      }
    };
    setChildren(root, 
      h('h2', null, 'Settings'),
      h('p', { class: 'lead' }, 'The app contacts the level library and, at start, the project’s page for a small settings file and for news of a new version. If you install the song helper, the app downloads it from the yt-dlp project, and the helper then contacts the links levels were built with. The Maintainer page, when it is switched on, reads the library’s submissions on GitHub. Nothing else is sent anywhere.'),
      ...field('index_source', 'Level library', 'A folder of packed levels on this computer, or the web address of an index.json. Empty: '
        + (state.overview.public_library ? 'the public library.' : 'the public library, once there is one (none yet).'), { directory: true, title: 'Choose the library folder' }),
      ...field('adb_path', 'adb', 'Leave empty to use the adb on this computer, or the copy inside the app.', { multiple: false, title: 'Choose the adb program' }),
      h('label', { for: 'setting-offset' }, 'Largest start difference (seconds)'),
      h('p', { class: 'small muted' }, 'If the music in your file starts earlier or later than in the charted recording by up to this much, the app trims or pads it. Beyond it the app asks you to look first.'),
      offset,
      h('label', { class: 'inline', for: 'setting-manual' }, manual, ' Always add song files myself (don’t ask about the helper)'),
      h('label', { class: 'inline', for: 'setting-maintainer' }, maintainer, ' Show the Maintainer page'),
      h('p', { class: 'small muted' }, 'For the library’s maintainer: its open submissions on GitHub, to play and to accept or reject. It changes nothing for anyone else.'),
      h('label', { class: 'inline', for: 'setting-opaque-see-through' }, solid, ' Draw see-through materials solid'),
      h('p', { class: 'small muted', id: 'setting-opaque-see-through-help' }, 'Turn this on if glass or glows in a level look wrong or invisible in your game. Gunkata then sets your game up again.'),
      h('p', null, ''),
      h('div', { class: 'row' }, button('Save', save, 'action')),
      notice,
      h('h3', null, 'Your game'),
      h('div', { id: 'game-panel' }),
      h('h3', null, 'Enemy packs'),
      h('div', { id: 'packs-panel' }),
      h('h3', null, 'Song helper'),
      h('div', { class: 'panel', id: 'helper-panel' }),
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
        h('div', { class: 'row' }, button(state.updateChecking || update.phase === 'checking' ? 'Looking…' : 'Check now', checkNow, 'plain', state.updateChecking || update.supported === false || (update.phase && update.phase !== 'idle')),
          update.available && update.phase === 'idle' ? button('Install and restart', installUpdate, 'action') : null),
        updateNote),
      h('h3', null, 'Where the app keeps its files'),
      h('p', { class: 'mono muted' }, state.overview.data_dir),
      steamOffered() ? h('p', { class: 'small muted' }, 'On this PC the app also changes three files in Pistol Whip’s Steam folder when you set Gunkata up (the originals are kept in “Pistol Whip.gunkata-backup” beside it), and puts levels in the game’s levels folder under the Public folder. Nothing else.') : null,
      h('p', { class: 'small muted' }, 'Settings, downloaded levels, built ZIPs, under sequences/ the enemy movements read from your own game, under song-cache/ the songs the helper fetched, under tools/ the helper, under my-levels/ the levels you built and added on the My levels page (with their songs, kept only on this computer), under submissions/ the levels packed by “Submit a level” (the submission file itself goes to your Downloads folder), and under modkit/ the backup of your game file. Version ' + state.overview.version + '.'));
    renderGamePanel();
    renderHelperPanel();
    renderActivity();
    if (onSteam()) { if (!state.steam && !state.steamChecking) loadSteam(); }
    else if (!state.modkit && !state.modkitError && !state.modkitChecking && state.serial) loadModkit();
  }

  // What the helper and the song cache are now, without touching what is typed in the fields of the Settings page.
  async function refreshHelper() {
    const fresh = await invoke('overview');
    for (const key of ['song_helper', 'song_helper_home', 'song_cache_dir', 'song_cache_bytes', 'song_cache_files']) state.overview[key] = fresh[key];
  }

  // Installing and updating download a program: a job, with a bar and Cancel. Removing and clearing are done at once.
  async function helperAction(action) {
    if (busy() || state.helperBusy) return undefined;
    state.helperError = null;
    if (action === 'install' || action === 'update') {
      helperJob(action, async () => {
        if (action === 'install') {
          await saveChoice('helper');
          const manual = document.getElementById('setting-manual');
          if (manual) manual.checked = false;
        }
        await refreshHelper();
      }, (error) => { state.helperError = error; });
      return undefined;
    }
    state.helperBusy = action;
    renderHelperPanel();
    try {
      if (action === 'clear') await invoke('clear_song_cache');
      else await invoke('song_helper', { action });
      await refreshHelper();
    } catch (error) {
      state.helperError = error;
    }
    state.helperBusy = '';
    return renderHelperPanel();
  }

  // Settings, "Song helper": what it is, its version, where it lives, and the songs it has fetched. Drawn on its
  // own, like the game panel, so its progress does not reset what is typed in the fields above it.
  function renderHelperPanel() {
    const root = document.getElementById('helper-panel');
    if (!root || !state.overview) return;
    const about = state.overview;
    const helper = about.song_helper || {};
    const working = busy() && (state.job.kind === 'helper_install' || state.job.kind === 'helper_update');
    const idle = !busy() && !state.helperBusy;
    const showFolder = (path) => invoke('reveal', { path }).catch((error) => { state.helperError = error; renderHelperPanel(); });
    setChildren(root, 
      h('div', { class: 'row spread' }, h('strong', null, 'yt-dlp'),
        h('span', { class: 'status ' + (helper.found ? 'ok' : '') }, helper.found ? (helper.managed ? 'Installed by Gunkata' : 'Found on this computer') : 'Not installed')),
      h('p', { class: 'small muted' }, 'A free program from the yt-dlp project, not part of Gunkata. With it, the app fetches each song from the link its level was built with. It is only installed when you ask. You are responsible for having the right to the audio you fetch.'),
      helper.found ? h('p', { id: 'helper-version' }, 'Version ' + helper.version) : null,
      helper.found ? h('p', { class: 'small', id: 'helper-where' }, 'Where it lives: ', h('span', { class: 'mono muted' }, helper.path),
        helper.managed ? ' (in the app’s data folder, outside the app itself)' : '')
        : h('p', { class: 'small muted', id: 'helper-where' }, helper.installable === false ? 'There is no helper for this kind of computer. If you install yt-dlp yourself, the app finds it.'
          : 'When you install it, it is kept at ' + (about.song_helper_home || 'the app’s data folder') + ', outside the app itself.'),
      h('div', { class: 'row' },
        helper.found ? null : button(working ? 'Working…' : 'Install helper', () => helperAction('install'), 'action', !idle || helper.installable === false),
        helper.found && helper.managed ? button(working ? 'Working…' : 'Update helper', () => helperAction('update'), 'plain', !idle) : null,
        helper.found && helper.managed ? button(state.helperBusy === 'remove' ? 'Removing…' : 'Remove helper', () => helperAction('remove'), 'danger', !idle) : null,
        helper.found && helper.managed ? button('Show its folder', () => showFolder(helper.path)) : null),
      helper.found && !helper.managed ? h('p', { class: 'small muted' }, 'This copy was not installed by Gunkata: update or remove it the way you installed it (for example “brew upgrade yt-dlp”).') : null,
      busy() && !working ? h('p', { class: 'small muted', id: 'helper-wait' }, 'The helper can be installed, updated or removed when what is running now has finished (its progress is at the top of the window).') : null,
      jobPanel(['helper_install', 'helper_update']),
      state.helperError ? errorBox(state.helperError) : null,
      h('p', { id: 'song-cache' }, 'Fetched songs kept on this computer: ' + (about.song_cache_files || 0) + ' (' + View.fileSize(about.song_cache_bytes) + ').'),
      h('p', { class: 'small muted' }, 'They are kept in ' + (about.song_cache_dir || 'the app’s data folder') + ', so a level you send again needs no second download.'),
      h('div', { class: 'row' }, button(state.helperBusy === 'clear' ? 'Clearing…' : 'Clear fetched songs', () => helperAction('clear'), 'plain', !idle || !about.song_cache_files),
        about.song_cache_files ? button('Show the folder', () => showFolder(about.song_cache_dir)) : null));
  }

  // Settings, "Your game": whether Gunkata is on it, where the backup is, and the way back to the original.
  // Drawn on its own, so a job's progress does not reset what is typed in the fields above it.
  // Settings, "Your game", for Steam on this PC: Gunkata on it, where things are, and the two ways back.
  function renderSteamGamePanel(root) {
    const steam = state.steam;
    const restoring = busy() && state.job.kind === 'restore';
    setChildren(root, h('div', { class: 'panel' },
      state.steamError ? errorBox(state.steamError) : !steam ? h('p', { 'aria-live': 'polite' }, 'Looking for Pistol Whip on Steam…')
        : h('div', null,
          h('div', { class: 'row spread' }, h('strong', null, 'Pistol Whip on Steam' + (steam.game_version ? ' ' + steam.game_version : '')),
            h('span', { class: 'status ' + (steam.state === 'set_up' ? 'ok' : steam.state === 'not_set_up' ? '' : 'warn') }, steam.title)),
          steam.state === 'set_up' && !steam.needs_steam_verify ? null : h('p', { class: 'small' }, steam.message),
          steam.needs_steam_verify ? h('p', { class: 'small' }, steam.hint) : null,
          steam.needs_steam_verify ? verifyButton() : null,
          h('p', { class: 'small muted' }, 'Your original files are kept beside the game folder, in “Pistol Whip.gunkata-backup”. Two ways back to them: “Restore original game” here, or in Steam: right-click Pistol Whip, Properties, Installed Files, “Verify integrity of game files”.'),
          steamDetails()),
      h('div', { class: 'row' },
        button(restoring ? 'Working…' : 'Restore original game', confirmRestore, 'danger', busy() || !steam || !steam.can_restore),
        button('Open Setup', () => go('setup'), 'plain')),
      jobPanel('restore')));
    renderActivity();
  }

  function renderGamePanel() {
    const root = document.getElementById('game-panel');
    if (!root) return;
    if (onSteam()) return renderSteamGamePanel(root);
    const status = state.modkit;
    const kind = status && status.file.kind;
    const word = !status ? '' : { stock: 'Original game file: Gunkata is not set up', patched: 'Gunkata is set up', unknown: 'Unknown game file', missing: 'Game file missing' }[kind];
    const original = View.originalNote(status);
    const restoring = busy() && state.job.kind === 'restore';
    setChildren(root, h('div', { class: 'panel' },
      !state.serial ? h('p', null, 'No headset is selected. ', button('Open the Device page', () => go('device')))
        : state.modkitError ? errorBox(state.modkitError, h('div', { class: 'row' }, button('Check again', loadModkit, 'plain', state.modkitChecking)))
        : !status ? h('p', { 'aria-live': 'polite' }, 'Checking the game file on the headset…')
        : h('div', null,
          h('div', { class: 'row spread' }, h('strong', null, 'Pistol Whip ' + status.game.version), h('span', { class: 'status ' + (kind === 'patched' ? 'ok' : kind === 'stock' ? '' : 'warn') }, word)),
          h('p', { class: 'small muted' }, status.file.label + (status.file.features.length ? ': ' + status.file.features.map(View.featureName).join(', ') : '')),
          h('div', { id: 'original-note', class: original.elsewhere ? '' : 'small muted' }, original.lines.map((line) => h('p', null, line)))),
      ownershipBox(),
      h('div', { class: 'row' },
        button(restoring ? 'Working…' : 'Restore original game', confirmRestore, 'danger', busy() || !status || !status.version_supported || !original.restore || patchBlocked()),
        button('Open Setup', () => go('setup'), 'plain')),
      status && kind === 'stock' ? h('p', { class: 'small muted' }, 'The headset has the original game file: there is nothing to restore.') : null,
      status && original.restore ? h('p', { class: 'small muted' }, '“Restore original game” copies your own untouched game file back to the headset. Gunkata’s levels then stop working until you set it up again; the backup stays where it is.') : null,
      jobPanel('restore')));
    renderActivity();
  }

  // Settings, "Enemy packs": the enemies in the game and on this computer, who made them, which levels use them.
  async function loadPacks() {
    try {
      state.packs = await invoke('enemy_packs', onSteam() ? { serial: '', target: 'steam' } : { serial: state.serial || '' });
      state.packsError = null;
    } catch (error) {
      state.packsError = error;
    }
    renderPacksPanel();
  }

  async function removePack(pack) {
    state.packsError = null;
    const drop = async () => {
      try { await invoke('remove_pack', Object.assign({ sha256: pack.sha256 }, onSteam() ? { serial: '', target: 'steam' } : { serial: state.serial || '' })); } catch (error) { state.packsError = error; }
      return loadPacks();
    };
    if (pack.in_game) {
      const sure = await dialog.confirm('Take "' + (pack.name || pack.id) + '" out of your game?\n\n' + (onSteam() ? 'No installed level needs it. ' + View.REBUILD_TIME_STEAM + ' Close Pistol Whip first.'
        : 'No level on the headset needs it. ' + View.REBUILD_TIME + ' Pistol Whip is closed during the copy.'),
        { title: 'Remove enemy pack', kind: 'warning' });
      if (!sure) return undefined;
      return syncPacks(drop);
    }
    return drop();
  }

  function renderPacksPanel() {
    const root = document.getElementById('packs-panel');
    if (!root) return;
    const packs = state.packs;
    const off = !!state.overview && state.overview.packs_enabled === false;
    const row = (pack) => {
      const used = (pack.used_by || []).length;
      const where = pack.builtin ? 'Part of Gunkata' : [pack.in_game ? 'in your game' : 'not in your game', pack.stored ? View.sizeText(pack.stored_bytes) + ' on this computer' : null].filter(Boolean).join(' · ');
      return h('tr', { class: 'pack-row' },
        h('td', null, h('div', null, h('strong', null, pack.name || pack.id), pack.author ? ' by ' + pack.author : ''), h('div', { class: 'small muted' }, where)),
        h('td', { class: 'small' }, pack.builtin ? 'Every Gunkata level may use it' : used ? 'Used by ' + pack.used_by.join(', ') : 'No level on the headset uses it'),
        h('td', null, pack.builtin ? null : button('Remove', () => removePack(pack), 'danger', busy() || used > 0)));
    };
    setChildren(root, h('div', { class: 'panel' },
      h('p', { class: 'small muted' }, 'A level can bring its own enemies as a pack of plain data. The app checks each pack and adds it to your game when you send the level. Marines and Programs come with Gunkata.'),
      off ? h('p', { id: 'packs-switched-off' }, h('span', { class: 'status warn' }, 'Adding enemies is switched off for the moment.'), ' Levels that bring their own are not available right now; everything else works.') : null,
      state.packsError ? errorBox(state.packsError) : null,
      !packs ? h('p', { 'aria-live': 'polite' }, 'Looking…')
        : packs.length ? h('table', { id: 'packs-table' }, h('tbody', null, packs.map(row)))
        : h('p', { class: 'muted' }, 'None yet.'),
      jobPanel('packs_sync')));
  }

  function showMaintainerTab() {
    const tab = document.getElementById('tab-maintainer');
    if (tab) tab.classList.toggle('hidden', !(state.overview && state.overview.settings.maintainer));
  }

  // ---------------------------------------------------------------- updates: one small banner, never a dialog

  async function installUpdate() {
    // The banner says "Downloading" from the click on; the backend's own figures follow.
    if (state.update && state.update.phase === 'idle') state.update = Object.assign({}, state.update, { phase: 'downloading', downloaded: 0, total: null });
    renderBanner();
    try {
      await invoke('update_install');
      state.update = await invoke('update_status');
    } catch (error) {
      // Quiet: the reason is on the Settings page. The banner goes back to what the backend says.
      try { state.update = await invoke('update_status'); } catch (again) { /* the banner keeps its last state */ }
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
    // News about the library from the remote config: shown until closed, once per id.
    const notes = View.notesToShow(about.notes, about.settings && about.settings.notes_seen);
    if (notes) {
      parts.push(h('div', { class: 'library-notes', id: 'library-notes', role: 'status' },
        notes.title ? h('strong', null, notes.title) : null,
        notes.body ? h('div', { class: 'notes' }, notes.body) : null,
        h('div', { class: 'row' },
          (notes.levels || []).length ? button(notes.levels.length === 1 ? 'Show this level' : 'Show these levels', () => showNotesLevels(notes), 'action') : null,
          button('Close', () => closeNotes(notes)))));
    }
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
    setChildren(root, ...parts);
  }

  // The notes are closed for good once seen: their id is kept in the settings.
  async function closeNotes(notes) {
    if (!state.overview) return;
    state.overview.settings.notes_seen = notes.id;
    renderBanner();
    try { await invoke('save_settings', { settings: state.overview.settings }); } catch (error) { /* shown again next start */ }
  }

  // "Show these levels": the Library with only the levels the notes are about.
  function showNotesLevels(notes) {
    state.filters = Object.assign({}, state.filters, { slugs: notes.levels.slice(), slugsWhy: 'notes' });
    state.level = null;
    closeNotes(notes);
    show('library');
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
    // A job the backend is still running (the window was reloaded): draw it, with its Cancel.
    invoke('job_status').then((view) => { if (view && view.running && !state.job) adoptRunning(); }).catch(() => {});
    try {
      state.overview = await invoke('overview');
      state.serial = state.overview.settings.serial || '';
    } catch (error) {
      setChildren(page('device'), errorBox(error));
    }
    showMaintainerTab();
    // Levels an assistant handed over while the app was closed are imported now, and again whenever the window comes back.
    loadMine('launch');
    window.addEventListener('focus', () => { loadMine('focus'); });
    invoke('update_status').then((found) => { state.update = found; renderBanner(); }).catch(() => {});
    renderBanner();
    if (state.overview && state.overview.welcome) showWelcome();
    const firstRun = !!state.overview && !state.overview.settings.setup_done;
    document.body.classList.toggle('first-run', firstRun);
    show(firstRun ? 'setup' : 'library');
    if (firstRun) return;                      // the guide looks for the headset itself
    if (steamOffered()) {
      invoke('steam_status').then((found) => { state.steam = found; updateChip(); if (['library', 'installed', 'settings'].includes(state.page)) show(state.page); loadInstalledVersions(); }).catch(() => {});
    }
    // Find the headset in the background, so every page knows it without a visit to the Device page.
    invoke('devices').then((found) => {
      if (state.devices) return;
      state.devices = found;
      state.serial = View.pickHeadset(found.devices, state.serial);
      updateChip();
      if (state.page === 'installed') loadInstalled();
      else if (state.page === 'library' || state.page === 'maintainer' || state.page === 'device') rerender();
      loadInstalledVersions();
      // Whether Gunkata is on the game, so a level can say so before anything is sent.
      const device = headset();
      if (device && device.game && device.game.installed && !state.modkit) loadModkit();
    }).catch(() => {});
  }

  start();
})();
