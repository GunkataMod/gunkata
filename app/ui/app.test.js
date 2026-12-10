// The window itself (app.js) driven through a stand-in document and a stand-in backend.
// What is tested here is what the person sees and which backend commands a click leads to.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { makePage } = require('./testdom.js');
const View = require('./view.js');

const PAGES = ['setup', 'device', 'library', 'mine', 'installed', 'make', 'submit', 'maintainer', 'settings', 'about'];
const LINK = 'https://www.youtube.com/watch?v=charted';
const KIT = ['obstacleSet:Hidden', 'materials:Flat', 'materials:Paint', 'enemySet:Marines', 'enemySet:Programs'];
// The backend's `modkit_status`: the original game file (Gunkata not set up), and a game with Gunkata on it.
const MODKIT = { game: { installed: true, version: '1.6.0.2' }, supported_version: '1.6.0.2', version_supported: true,
  file: { kind: 'stock', sha256: 'aa', label: 'Original game file', features: [] }, backup_present: true, backup_path: '/data/modkit/backup/x.obb', built_present: false,
  patcher_found: true, patcher_version: '1', patcher_problem: '', gun_entry: false, kit_features: KIT };
const PATCHED = Object.assign({}, MODKIT, { file: { kind: 'patched', sha256: 'bb', label: 'Mod kit 1 built on this computer', features: KIT } });
// The backend's `steam_status` (core/src/steam.rs, Status) for a Steam copy of the game on this PC.
const MODIO = 'The first time you open REMIXES on Steam, Pistol Whip asks whether you agree to mod.io (the game\'s mod service) creating an account for you from your Steam display name, avatar and ID, and to Cloudhead Games\' EULA and Privacy Policy. Your levels are listed under Remixes > Local only after you choose I AGREE.';
const STEAM_NOT_SET_UP = { supported: true, found: true, state: 'not_set_up', title: 'Not set up yet', message: 'Your game has its original files: Gunkata is not set up on it yet.',
  hint: 'Press "Set up Gunkata".', running: false, can_setup: true, can_restore: false, game_dir: 'D:\\SteamLibrary\\steamapps\\common\\Pistol Whip', library: 'D:\\SteamLibrary',
  build_id: '26254672', chosen: false, game_version: '1.6.0.3', sideloads: 'C:\\Users\\Public\\PistolWhip\\Sideloads', kit_version: '', app_kit_version: '0.9.0', update_note: '',
  features: [], packs: [], patcher_found: true, patcher_problem: '', kit_features: KIT, modio_note: MODIO };
const STEAM_SET_UP = Object.assign({}, STEAM_NOT_SET_UP, { state: 'set_up', title: 'Set up', message: 'Gunkata is set up on your game.', can_restore: true, kit_version: '0.9.0', features: KIT });


function level(slug, extra) {
  return Object.assign({ slug, title: 'Song ' + slug + ' - Arena', description: 'A level.', song: { title: 'Song ' + slug, artist: 'Artist' },
    mapper: 'Mapper', duration_seconds: 180, tempo_bpm: 120, difficulties: ['Normal'], requires: [], sequences: ['A'], counts: { enemies: { Normal: 10 } },
    cover: slug + '/cover.png', previews: [], source: { kind: 'link', url: LINK }, tags: ['arena'], added: '2026-11-01',
    workout: { squats_per_minute: 2, leans_per_minute: 3, strikes_per_minute: 1, intensity: 8 }, page: 'https://o.github.io/r/index.html#' + slug,
    audio_included: false }, extra || {});
}

// An entry of My levels as the backend sends it (core/src/mine.rs, Entry).
function mineEntry(id, extra) {
  return Object.assign({ id, title: 'Built ' + id, song_title: 'Song ' + id, artist: 'Me', mapper: '', description: '', kind: 'gunkata', requires: ['obstacleSet:Hidden'],
    packs: [], sha256: 'sha-' + id, bytes: 1000, seconds: 200, added: 1765238400, updated: 1765238400, revision: 1, has_cover: false, source_name: id + '.zip',
    remote_zip: 'Gunkata-my_' + id + '.zip', remote_folder: 'Gunkata-my_' + id, zip_path: '/data/my-levels/levels/' + id + '/level.zip', installs: {} }, extra || {});
}

const flush = async () => { for (let i = 0; i < 12; i += 1) await new Promise((resolve) => setImmediate(resolve)); };

// Start the app against a backend whose state the test owns. Returns handles to look and press with.
async function boot(options) {
  // Unless a test is about the welcome note, the app has been started on this computer before.
  options = Object.assign({ disk: { seen: true, otherData: true } }, options || {});
  const world = Object.assign({
    settings: { serial: 'Q1', setup_done: true, song_choice: '', maintainer: false, review_dir: '', index_source: '', adb_path: '', max_offset_seconds: 5 },
    helper: { found: false, path: '', version: '', managed: false, problem: 'not installed', installable: true },
    levels: [level('one'), level('two')],
    ratings: { one: { average: 4.25, count: 4, thread: 'https://github.com/o/r/issues/7' } },
    picked: null,            // what the next file picker returns
    remembered: {},          // slug -> file, as the backend remembers hand-chosen files
    reviews: [],
    queue: [],               // the open submissions the Maintainer page reads (core/src/intake.rs, Submission)
    fetched: {},             // issue -> the review folder `review_fetch` writes
    account: null, ghAccount: null, ghFound: false, pending: null, tested: [], posted: [], replyAsked: [],
    reply: { state: 'waiting', text: '', link: '' },
    submission: null,
    version: '0.1.0',
    tipUrl: '',
    // The app's data folder as far as the welcome note goes: the backend shows the note only when there is
    // no "seen" flag and no other data, and sets the flag at once (core/src/welcome.rs, tested in Rust).
    disk: { seen: false, otherData: false },
    // Updates as the backend reports them, and what "Check now" will find.
    update: { current: '0.1.0', automatic: true, supported: true, phase: 'idle', available: null, last_check: 0, last_error: '', downloaded: 0, total: null },
    nextUpdate: null,
    ownership: { ok: true, configured: true, message: '', reason: '', checks: [], overridden: false },
    modkit: PATCHED,         // unless a test is about setup, Gunkata is on the game
    motd: '',
    updateRequired: false,
  }, options || {});
  const reviewSession = () => ({ account: world.account, gh_found: world.ghFound, pending: world.pending, repository: 'o/r', tested: world.tested });
  const firstLaunch = !world.disk.seen && !world.disk.otherData;
  world.disk.seen = true;
  let welcomeGiven = false;
  const calls = [];
  const listeners = {};
  const document = makePage(PAGES);
  const backend = {
    overview: () => ({ welcome: firstLaunch && !welcomeGiven && (welcomeGiven = true), repository_url: 'https://github.com/owner/gunkata', tip_url: world.tipUrl,
      licences_url: 'https://github.com/owner/gunkata/blob/main/app/THIRD_PARTY.md',
      settings: world.settings, data_dir: '/data', adb: { found: true, help: [] }, public_library: true, version: world.version,
      song_helper: world.helper, song_helper_home: '/data/tools/yt-dlp', song_cache_dir: '/data/song-cache',
      song_cache_bytes: world.cacheBytes || 0, song_cache_files: world.cacheFiles || 0, repository: 'o/r', licences: ['own work', 'CC0-1.0'],
      motd: world.motd, update_required: world.updateRequired, api_base: '', features: {}, packs_enabled: world.packsEnabled !== false,
      steam_supported: !!world.steamSupported, notes: world.notes || null }),
    devices: () => ({ adb: { found: true, help: [], name: 'adb', path: '/adb', version: '1' }, help: [], supported_modkit_version: '1.6.0.2',
      devices: world.noHeadset ? [] : [{ serial: 'Q1', usable: true, is_quest: true, model: 'Quest 3', game: { installed: true, version: '1.6.0.2' }, ownership: world.ownership }] }),
    // Pistol Whip on Steam (Windows only): what the backend's `steam_status` says, and the folder a test picks.
    steam_status: () => { if (!world.steamSupported) throw new Error('steam_status on a system without Steam support'); return world.steam; },
    steam_choose: (args) => { world.steam = Object.assign({}, world.steam, { found: !!args.folder || world.steam.found, chosen: !!args.folder, game_dir: args.folder }); return world.steam; },
    steam_launch: () => {},
    steam_validate: () => {},
    update_status: () => world.update,
    update_check: () => { if (world.nextUpdate) world.update = Object.assign({}, world.update, world.nextUpdate); return world.update; },
    update_install: () => { world.update = Object.assign({}, world.update, { phase: 'downloading', downloaded: 0, total: 1000 }); },
    modkit_status: async () => { if (world.holdStatus) await world.holdStatus; if (world.modkitFails) throw world.modkitFails; return world.modkit; },
    load_library: () => {
      if (world.libraryFails) throw world.libraryFails;
      return { format: 3, title: 'Test library', levels: world.levels, ratings: { levels: world.ratings }, how: world.libraryHow || 'fresh', has_pages: true, problem: world.libraryProblem || null };
    },
    library_image: () => 'data:image/png;base64,',
    save_settings: (args) => { world.settings = Object.assign({}, args.settings); },
    song_plan: async (args) => {
      if (world.hold) await world.hold;
      const entry = world.levels.concat(world.reviews.map((item) => item.level), Object.values(world.fetched).map((item) => item.level), world.queue.filter((item) => item.fetched).map((item) => item.fetched.level)).find((item) => item.slug === args.slug);
      const plan = { source_url: (entry.source && entry.source.url) || '', helper_found: false, file: '',
        backup_urls: (entry.backup_sources || []).map((backup) => backup.url), recording: View.recordingLine(entry) };
      if (entry.audio_included) return Object.assign(plan, { mode: 'included' });
      if (world.remembered[args.slug]) return Object.assign(plan, { mode: 'remembered', file: world.remembered[args.slug] });
      if (plan.source_url && world.settings.song_choice !== 'manual' && world.helper.found) return Object.assign(plan, { mode: 'fetch', helper_found: true });
      return Object.assign(plan, { mode: 'ask' });
    },
    song_helper: (args) => {
      if (args.action === 'remove') world.helper = { found: false, installable: true };
      return world.helper;
    },
    // A job: the step names come back at once. The song helper and a submission finish by themselves a moment
    // later, as their short jobs do, unless the test holds them (`holdJobs`) to look at the job while it runs.
    start_job: (args) => {
      if (world.running) throw { code: 'busy', message: 'Gunkata is still busy with the last thing you started.', hint: 'Its progress is shown at the top of the window, with a Cancel button.' };
      world.running = args.kind;
      const end = (payload) => setImmediate(() => { world.running = null; for (const handler of listeners['job-finished'] || []) handler({ payload: Object.assign({ kind: args.kind }, payload) }); });
      if (args.kind === 'helper_install' || args.kind === 'helper_update') {
        if (!world.holdJobs) {
          if (world.helperFails) end({ ok: false, result: null, error: { code: 'helper_checksum', message: 'The downloaded helper does not match the checksum.', hint: 'It was thrown away.' } });
          else {
            world.helper = { found: true, path: '/data/tools/yt-dlp', version: args.kind === 'helper_update' ? '2026.12.24' : '2026.11.01', managed: true, installable: true };
            end({ ok: true, result: world.helper, error: null });
          }
        }
        return ['Getting the list of checksums', 'Downloading the helper', 'Checking that it runs'];
      }
      if (args.kind === 'submit') {
        if (!world.holdJobs) end({ ok: true, result: world.submission, error: null });
        return ['Reading the level', 'Listening to the song', 'Preparing the audio', 'Packing the level and drawing its preview pictures', 'Checking the level', 'Writing the submission file'];
      }
      if (args.target === 'steam') {
        return args.kind === 'patch' ? ['Check your game', 'Set Gunkata up in your game\'s files', 'Check the game\'s files']
          : args.kind === 'restore' ? ['Check your game', 'Put your original files back', 'Check the game\'s files']
          : args.kind === 'packs_sync' ? ['Checking your game and what its levels need', 'Setting Gunkata up again with them']
          : ['Getting the level', 'Checking your game', 'Reading the enemy movements from your game (once)', 'Getting the song',
            'Checking it is the right recording', 'Building the level', 'Adding it to Pistol Whip', 'Verifying'];
      }
      return args.kind === 'patch' ? ['Check the headset and the game version', 'Back up your original game file to this computer', 'Build the patched game file on this computer',
        'Check the patched file', 'Stop the game and copy the patched file to the headset', 'Verify the copy on the headset']
        : args.kind === 'restore' ? ['Check the headset and the game version', 'Check the backup of your original game file', 'Stop the game and copy the original file to the headset', 'Verify the copy on the headset']
        : args.kind === 'packs_sync' ? ['Checking the headset and what its levels need', 'Rebuilding your game file and copying it to the headset']
        : args.serial && args.request && args.request.allow_rebuild ? ['Getting the level', 'Checking the headset', 'Adding the level\'s enemies to your game',
          'Reading the enemy movements from your game (once)', 'Getting the song', 'Checking it is the right recording', 'Building the level', 'Sending to headset', 'Verifying']
        : args.serial ? ['Getting the level', 'Checking the headset', 'Reading the enemy movements from your game (once)', 'Getting the song',
          'Checking it is the right recording', 'Building the level', 'Sending to headset', 'Verifying']
        : ['Getting the level', 'Reading the enemy movements from your game (once)', 'Getting the song', 'Checking it is the right recording', 'Building the level', 'Saving the ZIP'];
    },
    job_status: () => (world.jobView || { kind: '', running: false, steps: [] }),
    installed: () => world.installed || [],
    remove_installed: (args) => { world.installed = (world.installed || []).filter((item) => item.name !== args.name); return world.orphans || []; },
    enemy_packs: () => world.packList || [],
    remove_pack: (args) => {
      const found = (world.packList || []).find((pack) => pack.sha256 === args.sha256);
      if (found && found.in_game && !world.synced) throw { code: 'pack_in_game', message: 'It is in the game file on your headset.', hint: '' };
      world.packList = (world.packList || []).filter((pack) => pack.sha256 !== args.sha256);
    },
    remove_older: (args) => { world.installed = (world.installed || []).filter((item) => !(item.older && item.stem === args.stem)); },
    cancel_job: () => {},
    open_url: () => {},
    reveal: () => {},
    clear_song_cache: () => {},
    // The Maintainer page (core/src/intake.rs): the queue on GitHub and what this session holds.
    review_queue: () => { if (world.queueFails) throw world.queueFails; return { items: world.queue, session: reviewSession() }; },
    review_session: () => reviewSession(),
    review_use_gh: (args) => { if (args.enable && world.ghFails) throw world.ghFails; world.account = args.enable ? world.ghAccount : null; return reviewSession(); },
    review_fetch: (args) => { if (world.fetchFails) throw world.fetchFails; const found = world.fetched[args.issue]; world.queue.find((item) => item.issue === args.issue).fetched = found; return found; },
    review_reject_line: (args) => {
      const plain = String(args.reason || '').replace(/[\u0000-\u001f\u007f-\u009f\u2028\u2029]/g, ' ').split(/\s+/).filter(Boolean).join(' ');
      if (!plain) throw { code: 'no_reason', message: 'Write the reason first: the submitter reads it.', hint: '' };
      return '/reject ' + plain;
    },
    review_post: (args) => {
      const sub = world.queue.find((item) => item.issue === args.issue);
      const line = args.action === 'accept' ? sub.accept_line : '/reject ' + args.reason.split(/\s+/).filter(Boolean).join(' ');
      world.posted.push(Object.assign({ line }, args));
      world.pending = { issue: args.issue, line, comment_id: 77, posted_at: 0, seconds_left: 600 };
      return line;
    },
    review_reply: (args) => { world.replyAsked.push(args); const reply = world.reply; if (reply.state !== 'waiting') world.pending = null; return reply; },
    // My levels (core/src/mine.rs): the levels the person built, the files the hand-off folder could not give,
    // and what the next read imports from it (`inbox`: [{ title, outcome }], taken once).
    my_levels: () => {
      if (world.mineFails) throw world.mineFails;
      const imported = world.inbox || [];
      world.inbox = [];
      return { levels: world.mine || [], rejected: world.rejected || [], imported, inbox: '/data/my-levels/inbox' };
    },
    my_level_add: (args) => { if (world.addFails) throw world.addFails; return world.addResult || { entry: mineEntry('new', { zip_path: String(args.path) }), outcome: 'added' }; },
    my_level_remove: (args) => { world.mine = (world.mine || []).filter((entry) => entry.id !== args.id); },
    my_level_cover: () => 'data:image/png;base64,cover',
    // Swap the build the app holds with the one it kept (core/src/mine.rs, `restore`).
    my_level_restore: (args) => {
      if (world.restoreFails) throw world.restoreFails;
      const entry = (world.mine || []).find((item) => item.id === args.id);
      const sha = entry.sha256;
      Object.assign(entry, { sha256: entry.previous_sha256, previous_sha256: sha });
      return entry;
    },
    my_levels_dismiss: (args) => { world.rejected = args.name == null ? [] : (world.rejected || []).filter((item) => item.name !== args.name); },
    submit_describe: () => { if (world.describeFails) throw world.describeFails; if (world.described) return world.described; return { title: 'Mine - Stage', song_title: 'Mine', artist: 'Me', mapper: 'Me', description: 'Mine.', seconds: 100, requires: ['obstacleSet:Hidden'] }; },
  };
  const tauri = {
    core: { invoke: async (command, args) => {
      calls.push([command, args ? JSON.parse(JSON.stringify(args)) : {}]);
      if (!backend[command]) throw new Error('the test backend has no ' + command);
      return backend[command](args || {});
    } },
    dialog: { open: async () => { calls.push(['dialog.open', {}]); return world.picked; }, save: async () => '/out.zip',
      confirm: async (text) => { calls.push(['dialog.confirm', { text }]); return world.confirmAnswer !== false; } },
    event: { listen: (name, handler) => { (listeners[name] = listeners[name] || []).push(handler); } },
  };
  const windowListeners = {};
  const window = { __TAURI__: tauri, addEventListener: (name, handler) => { (windowListeners[name] = windowListeners[name] || []).push(handler); }, navigator: { clipboard: { writeText: async (text) => { world.clipboard = text; } } } };
  const context = vm.createContext({ window, document, console, setTimeout, clearTimeout });
  // The clock the window reads can be moved on (`app.later`), for what it does only after some time has passed.
  vm.runInContext('(function () { const now = Date.now; Date.now = function () { return now() + (globalThis.__skew || 0); }; })();', context);
  for (const file of ['welcome.js', 'view.js', 'app.js']) vm.runInContext(fs.readFileSync(path.join(__dirname, file), 'utf8'), context, { filename: file });
  await flush();
  const app = {
    world, calls, document,
    page: (name) => document.getElementById('page-' + name),
    overlay: () => document.getElementById('overlay'),
    // The first button on the page or dialog whose label starts with `label`.
    button: (label, root) => (root || document.body).querySelectorAll('button').find((node) => node.textContent.startsWith(label)),
    press: async (label, root) => {
      const found = app.button(label, root);
      assert.ok(found, 'a button "' + label + '"; there are: ' + (root || document.body).querySelectorAll('button').map((node) => node.textContent).join(' | '));
      await found.click();
      await flush();
    },
    emit: async (name, payload) => {
      if (name === 'job-finished') world.running = null;
      for (const handler of listeners[name] || []) handler({ payload });
      await flush();
    },
    // Press without waiting for what the click leads to: for looking at the window while the backend has not answered.
    tap: async (label, root) => {
      const found = app.button(label, root);
      assert.ok(found, 'a button "' + label + '"');
      found.click();
      await flush();
    },
    commands: (name) => calls.filter((call) => call[0] === name).map((call) => call[1]),
    // The jobs of one kind handed to the backend ("install" is a send or a save).
    jobs: (kind) => calls.filter((call) => call[0] === 'start_job' && call[1].kind === kind).map((call) => call[1]),
    activity: () => document.getElementById('activity'),
    later: (ms) => { context.__skew = (context.__skew || 0) + ms; },
    // The window comes to the front again.
    focus: async () => { for (const handler of windowListeners.focus || []) handler({}); await flush(); },
    openLevel: async (slug) => {
      const card = app.page('library').querySelectorAll('.card').find((node) => node.dataset.slug === slug);
      assert.ok(card, 'a card for ' + slug);
      await card.click();
      await flush();
    },
    finish: (result) => { world.running = null; return app.emit('job-finished', Object.assign({ kind: 'install', ok: true, result: { message: 'Installed.', audio: {} }, error: null }, result)); },
    fail: (error, kind) => { world.running = null; return app.emit('job-finished', { kind: kind || 'install', ok: false, result: null, error }); },
  };
  return app;
}

// ---------------------------------------------------------------- the song dialog

test('with no helper, sending a level opens one dialog that offers both ways', async () => {
  const app = await boot();
  await app.openLevel('one');
  await app.press('Send to headset');
  const overlay = app.overlay();
  assert.ok(overlay.classList.contains('open'));
  assert.equal(app.commands('start_job').length, 0, 'nothing starts until the person has chosen');
  const helper = overlay.querySelector('#song-helper-half');
  assert.match(helper.textContent, /Gunkata fetches each song from the link its level was built with\. That needs a small free helper \(yt-dlp\)/);
  assert.match(helper.textContent, /fetch songs for you from now on/);
  assert.ok(app.button('Install', helper));
  const manual = overlay.querySelector('#song-manual-half');
  assert.match(manual.textContent, /Get it yourself/);
  assert.ok(manual.textContent.includes(LINK), 'the link is shown as text that can be copied');
  assert.ok(app.button('Open link', manual) && app.button('Choose file…', manual) && manual.querySelector('#song-drop'));
  assert.match(overlay.textContent, /Don’t ask again — I’ll always add files myself/);
  await app.press('Open link', manual);
  assert.deepEqual(app.commands('open_url'), [{ url: LINK }]);
  // The same dialog every time, until one way is chosen.
  await app.press('Close', overlay);
  assert.ok(!overlay.classList.contains('open'));
  assert.equal(app.button('Send to headset').disabled, false, 'nothing is running: the button is back');
  await app.press('Send to headset');
  assert.ok(overlay.classList.contains('open') && overlay.querySelector('#song-helper-half'));
});

test('choosing Install installs the helper once; later sends go straight through', async () => {
  const app = await boot();
  await app.openLevel('one');
  await app.press('Send to headset');
  await app.press('Install', app.overlay());
  assert.equal(app.jobs('helper_install').length, 1);
  assert.equal(app.world.settings.song_choice, 'helper');
  assert.ok(!app.overlay().classList.contains('open'));
  const jobs = app.jobs('install');
  assert.equal(jobs.length, 1);
  assert.equal(jobs[0].request.audio, '', 'no file: the backend fetches the song');
  assert.equal(jobs[0].request.slug, 'one');
  await app.finish();

  // Another level, later: one click, no dialog, no file picker.
  await app.press('← All levels');
  await app.openLevel('two');
  await app.press('Send to headset');
  assert.ok(!app.overlay().classList.contains('open'));
  assert.equal(app.jobs('install').length, 2);
  assert.equal(app.commands('dialog.open').length, 0);
  assert.equal(app.jobs('helper_install').length, 1, 'the helper is not installed twice');
});

test('a failed helper install stays in the dialog and says why', async () => {
  const app = await boot({ helperFails: true });
  await app.openLevel('one');
  await app.press('Send to headset');
  await app.press('Install', app.overlay());
  assert.ok(app.overlay().classList.contains('open'));
  assert.match(app.overlay().querySelector('#song-helper-half').textContent, /does not match the checksum/);
  assert.equal(app.jobs('install').length, 0);
  assert.equal(app.button('Install', app.overlay()).disabled, false, 'it can be tried again');
  assert.equal(app.world.settings.song_choice, '');
});

test('choosing a file with "don\'t ask again" makes later sends open the file picker directly', async () => {
  const app = await boot({ picked: '/music/one.mp3' });
  await app.openLevel('one');
  await app.press('Send to headset');
  const tick = app.overlay().querySelector('#song-never');
  tick.checked = true;
  await tick.dispatch('change');
  await app.press('Choose file…', app.overlay());
  assert.equal(app.world.settings.song_choice, 'manual');
  assert.ok(!app.overlay().classList.contains('open'));
  assert.equal(app.commands('start_job')[0].request.audio, '/music/one.mp3');
  await app.finish();

  await app.press('← All levels');
  await app.openLevel('two');
  app.world.picked = '/music/two.mp3';
  const pickers = app.commands('dialog.open').length;
  await app.press('Send to headset');
  assert.ok(!app.overlay().classList.contains('open'), 'no dialog');
  assert.equal(app.commands('dialog.open').length, pickers + 1, 'the picker opens at once');
  assert.equal(app.commands('start_job')[1].request.audio, '/music/two.mp3');
  assert.equal(app.commands('song_helper').length, 0);
});

test('without the tick, a chosen file is used but the question comes back next time', async () => {
  const app = await boot({ picked: '/music/one.mp3' });
  await app.openLevel('one');
  await app.press('Send to headset');
  await app.press('Choose file…', app.overlay());
  assert.equal(app.world.settings.song_choice, '');
  assert.equal(app.commands('start_job')[0].request.audio, '/music/one.mp3');
  await app.finish();
  await app.press('← All levels');
  await app.openLevel('two');
  await app.press('Send to headset');
  assert.ok(app.overlay().classList.contains('open'));
});

test('a file dropped on the dialog is used like a chosen one', async () => {
  const app = await boot();
  await app.openLevel('one');
  await app.press('Send to headset');
  await app.emit('tauri://drag-drop', { paths: ['/music/dropped.flac'] });
  assert.ok(!app.overlay().classList.contains('open'));
  assert.equal(app.commands('start_job')[0].request.audio, '/music/dropped.flac');
});

test('when the fetch fails, the dialog comes back as its file half with the reason on top', async () => {
  const app = await boot({ helper: { found: true, path: '/usr/local/bin/yt-dlp', version: '2026.11.01', managed: false, installable: true } });
  await app.openLevel('one');
  await app.press('Send to headset');
  assert.ok(!app.overlay().classList.contains('open'), 'a yt-dlp already on the computer is used without asking');
  assert.equal(app.commands('start_job').length, 1);
  await app.fail({ code: 'link_dead', message: 'The link this level was built with no longer leads to the song.', hint: 'Add the song file yourself, and report the broken link so it can be fixed.' });
  const overlay = app.overlay();
  assert.ok(overlay.classList.contains('open'));
  assert.match(overlay.querySelector('#song-reason').textContent, /no longer leads to the song/);
  assert.equal(overlay.querySelector('#song-helper-half'), null, 'only the file half');
  const manual = overlay.querySelector('#song-manual-half');
  assert.ok(app.button('Choose file…', manual) && manual.querySelector('#song-drop') && manual.textContent.includes(LINK));
  await app.press('Report this level’s link as broken', overlay);
  assert.deepEqual(app.commands('open_url'), [{ url: 'https://o.github.io/r/index.html#one' }], 'reporting only opens the level\'s page');
  // The file half finishes the job.
  app.world.picked = '/music/one.mp3';
  await app.press('Choose file…', manual);
  assert.equal(app.commands('start_job')[1].request.audio, '/music/one.mp3');
  assert.ok(!overlay.classList.contains('open'));
});

test('backup links: the level page lists them, the song dialog names the recording and every link, and a blocked link says so', async () => {
  const backups = [{ kind: 'link', url: 'https://example.org/mirror' }, { kind: 'link', url: 'https://example.net/other', start_offset_hint: 2 }];
  const app = await boot({ levels: [level('one', { backup_sources: backups, release: 'Album version', duration_seconds: 285 }), level('two')],
    helper: { found: true, path: '/usr/local/bin/yt-dlp', version: '2026.11.01', managed: false, installable: true } });
  await app.openLevel('one');
  const page = app.page('library');
  assert.match(page.querySelector('#level-recording').textContent, /The recording: Artist – Song one, 4:45 long \(Album version\)\./);
  assert.match(page.querySelector('#backup-links').textContent, /tried in order when the link above does not play where you are/);
  assert.deepEqual(Array.from(page.querySelectorAll('.backup-link')).map((row) => row.querySelector('.mono').textContent), ['https://example.org/mirror', 'https://example.net/other']);
  assert.match(page.textContent, /from the backup links in order/);
  // A failed fetch: the reason, every link, and that any copy of the recording will do.
  await app.press('Send to headset');
  await app.fail({ code: 'region_blocked', message: 'The video is not available in your country.',
    hint: 'The level\'s link, ' + LINK + ': The video is not available in your country. The video may not be available in your country: a link that works in one country can be blocked in another. You can get the song yourself, anywhere you like, and choose the file.' });
  const overlay = app.overlay();
  assert.ok(overlay.classList.contains('open'));
  assert.match(overlay.querySelector('#song-reason').textContent, /not available in your country/);
  const manual = overlay.querySelector('#song-manual-half');
  assert.match(manual.querySelector('#song-recording').textContent, /It needs this recording: Artist – Song one, 4:45 long \(Album version\)\./);
  assert.match(manual.textContent, /It can be found at these links:/);
  assert.deepEqual(Array.from(manual.querySelectorAll('.song-link')).map((row) => row.querySelector('.mono').textContent), [LINK, 'https://example.org/mirror', 'https://example.net/other']);
  assert.match(manual.textContent, /You can get the song anywhere: Gunkata recognises the right recording by its sound/);
  await app.press('Close', overlay);
  // A level without backups shows none.
  await app.press('← All levels');
  await app.openLevel('two');
  assert.equal(app.page('library').querySelector('#backup-links'), null);
  assert.equal(app.page('library').querySelectorAll('.backup-link').length, 0);
});

test('each kind of fetch failure offers what helps', async () => {
  const cases = [
    ['fetched_different_recording', 'a different recording', ['Report this level’s link as broken'], ['Update the helper']],
    ['helper_outdated', 'has to be updated', ['Update the helper and try again'], ['Report this level’s link as broken']],
    ['no_network', 'could not reach', ['Try again'], ['Report this level’s link as broken', 'Update the helper']],
  ];
  for (const [code, words, offered, absent] of cases) {
    const app = await boot({ helper: { found: true, managed: true, installable: true, version: '1', path: '/data/tools/yt-dlp' } });
    await app.openLevel('one');
    await app.press('Send to headset');
    await app.fail({ code, message: 'The song was fetched, but it is a different recording; the helper has to be updated; this computer could not reach the site.',
      hint: 'Details: Rhythm match 0.04 (needs 0.35), tone match 0.10 (needs 0.6).' });
    const overlay = app.overlay();
    assert.ok(overlay.classList.contains('open'), code);
    assert.ok(overlay.querySelector('#song-reason').textContent.includes(words), code);
    assert.match(overlay.querySelector('#song-reason').textContent, /Rhythm match/, 'the figures are shown when it fails');
    for (const label of offered) assert.ok(app.button(label, overlay), code + ': ' + label);
    for (const label of absent) assert.equal(app.button(label, overlay), undefined, code + ': no ' + label);
    if (code === 'helper_outdated') {
      await app.press('Update the helper and try again', overlay);
      assert.equal(app.jobs('helper_update').length, 1);
      assert.equal(app.jobs('install').length, 2, 'and the send starts again');
    }
  }
});

test('a failure that is not about the song is shown where it happened, without the dialog', async () => {
  const app = await boot({ helper: { found: true, managed: true, installable: true } });
  await app.openLevel('one');
  await app.press('Send to headset');
  await app.fail({ code: 'already_installed', message: '"Song one - Arena" is already on the headset.', hint: 'Choose "Replace".' });
  assert.ok(!app.overlay().classList.contains('open'));
  await app.press('Replace');
  assert.equal(app.commands('start_job')[1].request.replace_existing, true);
});

test('a level with its audio included, or a song used before, is sent with no question', async () => {
  const app = await boot({ levels: [level('one', { audio_included: true, audio_licence: 'own work' }), level('two')], remembered: { two: '/music/two.mp3' } });
  for (const slug of ['one', 'two']) {
    await app.openLevel(slug);
    await app.press('Send to headset');
    assert.ok(!app.overlay().classList.contains('open'), slug);
    await app.finish();
    await app.press('← All levels');
  }
  assert.equal(app.commands('start_job').length, 2);
  assert.equal(app.commands('dialog.open').length, 0);
});

test('a send shows one bar and a plain stage name; the figures stay out unless it fails', async () => {
  const app = await boot({ helper: { found: true, managed: true, installable: true } });
  await app.openLevel('one');
  await app.press('Send to headset');
  const progress = (step, state, detail, fraction) => app.emit('job-progress', { kind: 'install', step, total: 8, label: '', state, detail: detail || '', fraction: fraction == null ? null : fraction });
  for (const step of [1, 2, 3]) { await progress(step, 'running'); await progress(step, 'done', 'detail of step ' + step); }
  await progress(4, 'running');
  let panel = app.page('library').querySelector('#send-panel');
  assert.equal(panel.querySelector('.bar').getAttribute('aria-busy'), 'true', 'no size is known yet: the bar is drawn as working');
  await progress(4, 'note', 'Fetching the song: 50.0%', 0.5);
  panel = app.page('library').querySelector('#send-panel');
  assert.equal(panel.querySelectorAll('.bar').length, 1);
  assert.equal(panel.querySelector('.bar').getAttribute('aria-valuenow'), '44', 'three of eight steps and half of the fourth');
  assert.equal(panel.querySelector('.bar').getAttribute('aria-busy'), 'false', 'the download says how far it is: the bar follows it');
  assert.equal(panel.querySelector('#send-stage').textContent, 'Getting the song (50.0%)…');
  assert.ok(!panel.textContent.includes('detail of step'), 'the stages are named; their details stay out');
  // Every stage is on screen by name, in order, with the one in hand marked.
  assert.deepEqual(panel.querySelectorAll('li').map((node) => node.textContent).slice(3), ['Getting the song', 'Checking it is the right recording', 'Building the level', 'Sending to headset', 'Verifying']);
  assert.deepEqual(panel.querySelectorAll('li').filter((node) => node.classList.contains('running')).map((node) => node.textContent), ['Getting the song']);
  await progress(4, 'done');
  await progress(5, 'running');
  await progress(5, 'done', 'It is the charted recording (rhythm match 0.98, tone match 1.00); it already lines up with the chart.');
  await progress(7, 'running');
  await progress(7, 'note', '2.0 MB of 4.0 MB', 0.5);
  assert.equal(app.page('library').querySelector('#send-stage').textContent, 'Sending to headset… 2.0 MB of 4.0 MB');
  await app.finish({ result: { message: 'Installed. Start Pistol Whip on the headset.', audio: { sha256: 'abc', onset_score: 0.98 } } });
  const done = app.page('library').querySelector('#send-panel').textContent;
  assert.match(done, /Installed\. Start Pistol Whip/);
  assert.ok(!/rhythm|tone match|sha256/i.test(done), done);
});

// ---------------------------------------------------------------- the library

test('a library of 250 levels draws only the cards near the view, and search, filters and sorting work on all of them', async () => {
  const levels = [];
  for (let i = 0; i < 250; i += 1) {
    levels.push(level('l' + String(i).padStart(3, '0'), { title: 'Level ' + String(i).padStart(3, '0'), duration_seconds: 60 + i, tempo_bpm: 100 + (i % 80),
      added: '2026-' + String(1 + (i % 12)).padStart(2, '0') + '-10', tags: [i % 5 === 0 ? 'neon' : 'hotel'], requires: i % 10 === 0 ? ['obstacleSet:Hidden'] : [],
      audio_included: i % 25 === 0, workout: { squats_per_minute: i / 10, leans_per_minute: 1, strikes_per_minute: 1, intensity: i / 5 } }));
  }
  levels[42].title = 'Zebra Crossing';
  const app = await boot({ levels, ratings: { l007: { average: 4.9, count: 3, thread: 'https://github.com/o/r/issues/1' }, l008: { average: 3, count: 9, thread: 'https://github.com/o/r/issues/2' } } });
  const root = app.page('library');
  const cards = () => root.querySelectorAll('.card');
  const slugs = () => cards().map((card) => card.dataset.slug);
  assert.equal(app.commands('load_library').length, 1, 'one request for the whole library');
  assert.ok(cards().length > 0 && cards().length <= 40, 'drawn: ' + cards().length);
  assert.match(root.querySelector('#library-count').textContent, /^250 levels$/);
  const grid = root.querySelector('#library-grid');
  assert.ok(parseInt(grid.style.paddingBottom, 10) > 10000, 'the rows not drawn are stood in for by space');

  // Scrolling moves the window; the number of cards stays small.
  const main = app.document.querySelector('main');
  main.scrollTop = 312 * 30;
  await main.dispatch('scroll');
  assert.ok(cards().length <= 40 && parseInt(grid.style.paddingTop, 10) > 5000);
  assert.ok(!slugs().includes(View().sortLevels(levels, 'newest')[0].slug), 'the top of the list is no longer drawn');
  main.scrollTop = 0;
  await main.dispatch('scroll');

  const set = async (id, value) => { const node = root.querySelector('#' + id); node.value = value; await node.dispatch(node.tagName === 'INPUT' ? 'input' : 'change'); await flush(); };
  await set('library-search', 'zebra');
  assert.deepEqual(slugs(), ['l042']);
  assert.match(root.querySelector('#library-count').textContent, /^1 of 250 levels$/);
  await set('library-search', 'no such level anywhere');
  assert.ok(!root.querySelector('#library-none').classList.contains('hidden'));
  await app.press('Clear filters', root);
  assert.match(root.querySelector('#library-count').textContent, /^250 levels$/);

  // Every level is a Gunkata level: no "stock game / needs mod kit" filter, and no such badge on a card.
  assert.equal(root.querySelector('#filter-kit'), null);
  assert.equal(root.querySelectorAll('.kit').length, 0);
  assert.doesNotMatch(root.textContent, /stock game|mod kit/i);
  await set('filter-tag', 'neon');
  assert.match(root.querySelector('#library-count').textContent, /^50 of 250/);
  await set('filter-audio', 'included');
  assert.match(root.querySelector('#library-count').textContent, /^10 of 250/);
  await set('filter-length', 'short');
  assert.deepEqual(slugs().sort(), ['l000', 'l025', 'l050']);
  await app.press('Clear filters', root) .catch(() => {});
  await set('filter-length', ''); await set('filter-tag', ''); await set('filter-audio', 'all');

  await set('library-sort', 'title');
  assert.deepEqual(slugs().slice(0, 2), ['l000', 'l001']);
  await set('library-sort', 'length');
  assert.equal(slugs()[0], 'l000');
  await set('library-sort', 'intensity');
  assert.equal(slugs()[0], 'l249');
  await set('library-sort', 'tempo');
  assert.equal(slugs()[0], 'l000');
  await set('library-sort', 'rating');
  assert.deepEqual(slugs().slice(0, 2), ['l007', 'l008']);
  await set('library-sort', 'newest');
  assert.equal(levels.find((item) => item.slug === slugs()[0]).added, '2026-12-10');

  function View() { return require('./view.js'); }
});

test('the level page shows the song link, the workout, what it needs, and the rating with a way to rate', async () => {
  const app = await boot({ levels: [level('one', { requires: ['obstacleSet:Hidden'], version: '1.2.0' }), level('two', { source: null })] });
  await app.openLevel('one');
  const text = app.page('library').textContent;
  for (const part of ['Song one - Arena', 'Artist – Song one', 'mapped by Mapper', LINK, 'Squats2.0 a minute: bars to duck under', 'Leans3.0 a minute', 'Strikes1.0 a minute', 'Version 1.2.0', '★ 4.3 (4 ratings)']) {
    assert.ok(text.includes(part), part);
  }
  // The game has everything the level uses, so no feature is listed and nothing is said about stock games.
  assert.doesNotMatch(text, /hidden obstacles|stock game|mod kit|unmodified game/i);
  assert.equal(app.page('library').querySelector('#kit-notice'), null);
  await app.press('Rate this level');
  await app.press('Open link');
  assert.deepEqual(app.commands('open_url'), [{ url: 'https://github.com/o/r/issues/7' }, { url: LINK }]);
  await app.press('← All levels');
  await app.openLevel('two');
  assert.match(app.page('library').textContent, /no link to it yet/);
  assert.equal(app.button('Rate this level'), undefined, 'no thread, no button');
  // With no link there is nothing to install a helper for: the dialog says so and offers the file.
  await app.press('Send to headset');
  assert.match(app.overlay().querySelector('#song-helper-half').textContent, /no link to its recording yet/);
  assert.equal(app.button('Install', app.overlay()), undefined);
});

test('a card shows the level\'s poster whole, the larger poster before the game cover; the level page names it for a screen reader', async () => {
  const app = await boot({ levels: [level('tall', { poster: 'tall/poster.jpg' }), level('plain'), level('bare', { cover: null })] });
  const root = app.page('library');
  const cardOf = (slug) => root.querySelectorAll('.card').find((node) => node.dataset.slug === slug);
  const asked = () => app.commands('library_image').map((call) => call.path);
  assert.ok(asked().includes('tall/poster.jpg') && !asked().includes('tall/cover.png'), 'the poster, and no second request while it reads');
  assert.ok(asked().includes('plain/cover.png'), 'an older level: its cover');
  for (const slug of ['tall', 'plain']) assert.ok(cardOf(slug).querySelector('.poster').querySelector('img'), slug + ' in a 9:16 frame');
  // No picture at all: the frame says the title instead.
  assert.ok(cardOf('bare').querySelector('.poster').classList.contains('empty'));
  assert.match(cardOf('bare').querySelector('.poster').textContent, /Song bare - Arena/);
  await app.openLevel('tall');
  const big = app.page('library').querySelector('.detail').querySelector('.poster').querySelector('img');
  assert.equal(big.getAttribute('alt'), 'Poster for Song tall - Arena');
});

test('cards show the intensity and squats a minute; the level page says the whole workout; the list filters and sorts by it', async () => {
  const hard = level('hard', { title: 'Hard - Grid', duration_seconds: 105.048, counts: { enemies: { Normal: 96 } },
    workout: { squats_per_minute: 7.4, leans_per_minute: 20.6, strikes_per_minute: 17.1, intensity: 52.5 } });
  const easy = level('easy', { title: 'Easy - Hotel', duration_seconds: 235.0093, counts: { enemies: { Normal: 244 } },
    workout: { squats_per_minute: 1.5, leans_per_minute: 5.9, strikes_per_minute: 21.4, intensity: 30.3 } });
  const old = level('old', { title: 'Old - Shed', workout: null });
  const app = await boot({ levels: [old, hard, easy] });
  const root = app.page('library');
  const cardOf = (slug) => root.querySelectorAll('.card').find((node) => node.dataset.slug === slug);
  assert.match(cardOf('hard').textContent, /High intensity.*7\.4 squats a minute/);
  assert.match(cardOf('easy').textContent, /Light intensity.*1\.5 squats a minute/);
  assert.match(cardOf('old').textContent, /Workout not measured/);
  assert.match(cardOf('hard').textContent, /1:45/, 'the length, as before');

  const slugs = () => root.querySelectorAll('.card').map((card) => card.dataset.slug);
  const set = async (id, value) => { const node = root.querySelector('#' + id); node.value = value; await node.dispatch('change'); await flush(); };
  await set('library-sort', 'intensity');
  assert.deepEqual(slugs(), ['hard', 'easy', 'old'], 'a level without the numbers lists, last');
  await set('library-sort', 'gentlest');
  assert.deepEqual(slugs(), ['easy', 'hard', 'old']);
  await set('library-sort', 'squats');
  assert.deepEqual(slugs(), ['hard', 'easy', 'old']);
  await set('filter-intensity', 'high');
  assert.deepEqual(slugs(), ['hard']);
  assert.match(root.querySelector('#library-count').textContent, /^1 of 3 levels$/);
  await set('filter-intensity', '');
  await set('filter-moves', 'few');
  assert.deepEqual(slugs(), ['easy']);
  assert.deepEqual(root.querySelector('#filter-moves').querySelectorAll('option').map((node) => node.textContent),
    ['Any squats and leans', 'Under 11.4 squats and leans a minute', '11.4 or more squats and leans a minute']);
  await set('filter-moves', 'many');
  await set('filter-intensity', 'light');
  assert.ok(!root.querySelector('#library-none').classList.contains('hidden'));
  await app.press('Clear filters', root);
  assert.deepEqual(slugs().sort(), ['easy', 'hard', 'old']);

  await app.openLevel('hard');
  const facts = root.querySelector('#workout-facts');
  assert.equal(facts.tagName, 'DL');
  assert.deepEqual(facts.querySelectorAll('dt').map((node) => node.textContent), ['Length', 'Intensity', 'Enemies', 'Squats', 'Leans', 'Strikes']);
  assert.match(facts.textContent, /High\. More squats and leans than nine in ten of Pistol Whip’s own Hard levels\./);
  assert.match(facts.textContent, /54\.8 a minute \(96 in all\)/);
  assert.match(root.querySelector('#intensity-rule').textContent, /against Pistol Whip’s own Hard levels/);
  await app.press('← All levels');
  await app.openLevel('old');
  assert.match(root.querySelector('#workout-facts').textContent, /Not measured for this level.*Length 3:00/);
  assert.equal(root.querySelector('#intensity-rule'), null);
});

// ---------------------------------------------------------------- submitting and reviewing

test('a finished job seen from another page shows no stray "null"', async () => {
  const app = await boot({ picked: '/levels/mine.zip',
    submission: { ok: true, slug: 'mine-stage', title: 'Mine - Stage', file: '/home/Downloads/mine-stage.gunkata-submission.zip', problems: [], issue_url: 'https://github.com/o/r/issues/new' } });
  await app.document.getElementById('tab-submit').click();
  await flush();
  const root = app.page('submit');
  await app.press('Choose the built level', root);
  const link = root.querySelector('#submit-source_url');
  link.value = LINK;
  await link.dispatch('input');
  await app.press('Check the level and make the submission file', root);
  assert.ok(root.querySelector('#submit-done'));
  for (const tab of ['settings', 'library', 'installed', 'about', 'make', 'device', 'setup', 'submit']) {
    await app.document.getElementById('tab-' + tab).click();
    await flush();
    assert.doesNotMatch(app.document.body.textContent, /null|undefined/, tab);
  }
  assert.match(app.document.getElementById('activity').textContent, /^$|making the submission file/);
});

test('the builder\'s own name is not offered as the mapper, and a submission needs one', async () => {
  const app = await boot({ picked: '/levels/mine.zip', described: { title: 'Mine - Stage', song_title: 'Mine', artist: 'Me', mapper: 'Gunkata', description: 'Mine.', seconds: 100, requires: ['obstacleSet:Hidden'] },
    submission: { ok: true, slug: 'mine-stage', title: 'Mine - Stage', file: '/home/Downloads/mine-stage.gunkata-submission.zip', problems: [], issue_url: 'https://github.com/o/r/issues/new' } });
  await app.document.getElementById('tab-submit').click();
  await flush();
  const root = app.page('submit');
  await app.press('Choose the built level', root);
  assert.equal(root.querySelector('#submit-mapper').value, '', 'every built level says "Gunkata": that is the tool, not the person');
  const link = root.querySelector('#submit-source_url');
  link.value = LINK;
  await link.dispatch('input');
  await app.press('Check the level and make the submission file', root);
  assert.equal(app.jobs('submit').length, 0, 'nothing is packed without a name to credit');
  assert.match(root.textContent, /Say who made this level/);
  const mapper = root.querySelector('#submit-mapper');
  mapper.value = 'Me';
  await mapper.dispatch('input');
  await app.press('Check the level and make the submission file', root);
  assert.equal(app.jobs('submit')[0].draft.mapper, 'Me');
  assert.equal(app.jobs('submit')[0].draft.kit_pull_request, '');
  assert.doesNotMatch(root.textContent, /Say who made this level/);
  // Enemies and colours travel with a level as packs, so nothing is asked about the kit...
  assert.equal(root.querySelector('#submit-kit_pull_request'), null);
  assert.doesNotMatch(root.textContent, /pull request/);
  // ...unless the level needs something a pack cannot carry: then it says so and takes the pull request's link, and nothing else.
  app.world.described = { title: 'Mine - Stage', song_title: 'Mine', artist: 'Me', mapper: 'Me', description: 'Mine.', seconds: 100,
    requires: ['obstacleSet:Hidden', 'soundSet:Lasers'], packs: [], packs_found: true, needs_kit_change: true };
  await app.press('Choose another level', root);
  assert.match(root.textContent, /a pack cannot carry \(soundSet:Lasers\)\. Open a pull request on the Gunkata repository with the change to the mod kit/);
  const kit = root.querySelector('#submit-kit_pull_request');
  kit.value = 'https://github.com/mikecerisano/gunkata/issues/3';
  await kit.dispatch('input');
  await app.press('Check the level and make the submission file', root);
  assert.equal(app.jobs('submit').length, 1);
  assert.match(root.textContent, /not the address of a pull request/);
  const again = root.querySelector('#submit-kit_pull_request');
  again.value = ' https://github.com/mikecerisano/gunkata/pull/12 ';
  await again.dispatch('input');
  await app.press('Check the level and make the submission file', root);
  assert.equal(app.jobs('submit')[1].draft.kit_pull_request, 'https://github.com/mikecerisano/gunkata/pull/12');
});

test('the submit page takes backup links, one per line, and which release the level was charted to', async () => {
  const app = await boot({ picked: '/levels/mine.zip', submission: { ok: true, slug: 'mine-stage', title: 'Mine - Stage', file: '/home/Downloads/mine-stage.gunkata-submission.zip', problems: [], issue_url: 'https://github.com/o/r/issues/new' } });
  await app.document.getElementById('tab-submit').click();
  await flush();
  const root = app.page('submit');
  await app.press('Choose the built level', root);
  const type = async (id, value) => { const node = root.querySelector('#submit-' + id); node.value = value; await node.dispatch('input'); };
  await type('source_url', LINK);
  await type('mapper', 'Me');
  assert.equal(root.querySelector('#submit-backup_urls').tagName.toLowerCase(), 'textarea');
  assert.match(root.textContent, /Backup links \(optional\)/);
  assert.match(root.textContent, /A video can be blocked in some countries/);
  await type('backup_urls', ' https://example.org/mirror \n\nhttps://example.net/other 2.5\n');
  await type('release_note', 'Album version');
  await app.press('Check the level and make the submission file', root);
  const draft = app.jobs('submit')[0].draft;
  assert.deepEqual(draft.backup_urls, ['https://example.org/mirror', 'https://example.net/other 2.5']);
  assert.equal(draft.release_note, 'Album version');
});

test('the submit page says what is wrong in plain words, or hands over the file and the filled-in form', async () => {
  const app = await boot({ picked: '/levels/mine.zip', submission: { ok: false, slug: 'mine-stage', title: 'Mine - Stage', file: '', issue_url: '',
    problems: [{ code: 'no_preview', message: 'The level has no preview image (files.previews is empty).' }, { code: 'audio_bitrate', message: 'audio.ogg: The audio averages 205 kbit/s; the limit is 192.' }] } });
  await app.document.getElementById('tab-submit').click();
  await flush();
  const root = app.page('submit');
  await app.press('Choose the built level', root);
  assert.equal(root.querySelector('#submit-song_title').value, 'Mine');
  const link = root.querySelector('#submit-source_url');
  link.value = LINK;
  await link.dispatch('input');
  const tags = root.querySelector('#submit-tags');
  tags.value = 'neon, city';
  await tags.dispatch('input');
  await app.press('Check the level and make the submission file', root);
  const draft = app.jobs('submit')[0].draft;
  assert.equal(draft.source_url, LINK);
  assert.deepEqual(draft.tags, ['neon', 'city']);
  assert.deepEqual(draft.backup_urls, [], 'no backup links: an empty list');
  assert.equal(draft.release_note, '');
  assert.equal(draft.include_audio, false);
  const problems = root.querySelector('#submit-problems').textContent;
  assert.match(problems, /did not pass 2 checks/);
  assert.match(problems, /No preview pictures could be drawn/);
  assert.match(problems, /The audio is over 192 kbit\/s/);
  assert.equal(app.button('Open submission page', root), undefined);

  app.world.submission = { ok: true, slug: 'mine-stage', title: 'Mine - Stage', file: '/home/Downloads/mine-stage.gunkata-submission.zip', problems: [],
    issue_url: 'https://github.com/o/r/issues/new?template=level-submission.yml&title=Submission%3A%20Mine' };
  await app.press('Check the level and make the submission file', root);
  assert.match(root.querySelector('#submit-done').textContent, /mine-stage\.gunkata-submission\.zip/);
  assert.match(root.querySelector('#submit-done').textContent, /drag the file into the box named “Submission file”/);
  assert.match(root.querySelector('#submit-done').textContent, /press “Create”/);
  assert.match(root.querySelector('#submit-done').textContent, /in your Downloads folder/);
  assert.match(root.querySelector('#submit-review').textContent, /^Submissions are reviewed by hand: each one is played before it is accepted\. This can take up to five days\. You will get a reply on your submission either way\.$/);
  await app.press('Open submission page', root);
  assert.deepEqual(app.commands('open_url'), [{ url: app.world.submission.issue_url }]);
  await app.press('Show the file', root);
  assert.deepEqual(app.commands('reveal'), [{ path: app.world.submission.file }]);
});

// ---------------------------------------------------------------- the Maintainer page

const SHA = 'd613be204ab2749e55533cd6d7fd7806ca4a142049f90ca25e8e0a96b204a3af';
const MAINTAINER = { serial: 'Q1', setup_done: true, song_choice: 'manual', maintainer: true, index_source: '', adb_path: '', max_offset_seconds: 5 };

// A submission as the backend's `review_queue` gives it (core/src/intake.rs, Submission).
function submission(issue, extra) {
  const group = (extra && extra.group) || 'ready';
  return Object.assign({ issue, issue_title: 'Submission: Level ' + issue, url: 'https://github.com/o/r/issues/' + issue, submitter: 'mapper' + issue,
    filed: '2026-11-30T19:48:46Z', labels: ['submission', group === 'replace' ? 'needs-maintainer' : group === 'fixes' ? 'needs-fixes' : 'ready-to-play'], group,
    marker: group === 'waiting' ? null : { sha256: SHA, ok: group !== 'fixes', replace: group === 'replace' },
    facts: { heading: 'ready to play', title: 'Level ' + issue, version: '1.0.0', slug: 'level-' + issue, song: 'Artist – Song', mapper: 'Mapper', length_seconds: 105,
      tempo_bpm: 120, squats_per_minute: 7.4, leans_per_minute: 20.6, strikes_per_minute: 17.1, brings_pack: false, kind: 'new', replaces: '', whose: '', file_bytes: 1000, problems: [] },
    accept_line: group === 'ready' ? '/accept d613be204ab2749e' : group === 'replace' ? '/accept d613be204ab2749e replace' : '', fetched: null, tested: false }, extra || {});
}

// What `review_fetch` returns: the review folder the install reads.
function fetchedItem(issue, levelEntry) {
  const folder = '/data/review/' + issue + '-' + levelEntry.slug;
  return { folder, pack: folder + '/' + levelEntry.slug, issue, author: 'mapper' + issue, url: 'https://github.com/o/r/issues/' + issue, fetched: '2026-11-30',
    ok: true, problems: [], level: levelEntry, sha256: SHA };
}

async function maintainerPage(options) {
  const app = await boot(Object.assign({ settings: MAINTAINER }, options));
  await app.document.getElementById('tab-maintainer').click();
  await flush();
  return app;
}

test('the Maintainer page is hidden, and never asks GitHub, until it is switched on', async () => {
  const hidden = await boot();
  assert.ok(hidden.document.getElementById('tab-maintainer').classList.contains('hidden'));
  assert.equal(hidden.commands('review_queue').length, 0);
  assert.ok(!hidden.page('maintainer').textContent.includes('Accept'));
  const app = await maintainerPage();
  assert.ok(!app.document.getElementById('tab-maintainer').classList.contains('hidden'));
  assert.equal(app.commands('review_queue').length, 1);
  // Nothing open: it says so.
  assert.match(app.page('maintainer').querySelector('#review-empty').textContent, /^Nothing to review: no submission is open\.$/);
  // GitHub cannot be read: the reason and a way to try again.
  app.world.queueFails = { code: 'rate_limited', message: 'GitHub\'s limit for reading without signing in is reached (60 requests an hour).', hint: 'Wait a while.' };
  await app.press('Refresh', app.page('maintainer'));
  assert.match(app.page('maintainer').textContent, /60 requests an hour/);
  assert.ok(app.button('Try again', app.page('maintainer')));
});

test('the queue groups submissions by their label and says what each one is, as text', async () => {
  const hostile = '<img src=x onerror=alert(1)> **bold** @someone';
  const app = await maintainerPage({ queue: [
    submission(5, { facts: Object.assign(submission(5).facts, { title: hostile }), submitter: '<b>evil</b>' }),
    submission(6, { group: 'replace', facts: Object.assign(submission(6).facts, { kind: 'other update', whose: 'alice', replaces: 'Old Level', brings_pack: true }) }),
    submission(8, { group: 'waiting', facts: Object.assign(submission(8).facts, { heading: '', title: '' }) }),
    submission(9, { group: 'fixes', facts: Object.assign(submission(9).facts, { heading: 'needs fixes', problems: ['no link (no_source): source is null'] }) })] });
  const root = app.page('maintainer');
  assert.equal(root.querySelector('#review-group-ready').textContent, 'Ready to play (2)');
  assert.equal(root.querySelector('#review-group-waiting').textContent, 'Being checked (1)');
  assert.match(root.querySelector('#review-group-fixes').textContent, /^Needs fixes \(1\)/);
  const rows = root.querySelectorAll('.review-item');
  assert.deepEqual(rows.map((row) => row.dataset.issue), ['5', '6', '8', '9']);
  // A stranger's title and login are text on the page, never markup.
  assert.ok(rows[0].textContent.includes(hostile) && rows[0].textContent.includes('#5 by <b>evil</b> · filed 30 Nov 2026'));
  assert.equal(root.querySelectorAll('img').length, 0);
  assert.equal(rows[0].querySelector('.review-facts').textContent, '1:45 · 7.4 squats a minute · A new level');
  assert.equal(rows[1].querySelector('.review-facts').textContent, '1:45 · 7.4 squats a minute · Brings its own enemies · Replaces a level submitted by someone else (alice): Old Level');
  assert.match(rows[1].textContent, /Replaces someone else’s level/);
  assert.ok(rows[2].textContent.includes('Submission: Level 8'));
  // Only the ready ones can be installed; the others are read-only, with their link.
  assert.ok(app.button('Install as test level', rows[0]) && app.button('Install as test level', rows[1]));
  for (const row of [rows[2], rows[3]]) {
    assert.ok(!app.button('Install as test level', row));
    assert.ok(app.button('Open the submission', row));
  }
  assert.match(rows[3].textContent, /no link \(no_source\): source is null/);
  assert.ok(!app.button('Accept', root) && !app.button('Reject', root) && !app.button('Copy the line', root), 'no decision in the list');
});

test('Install as test level fetches the checked file and sends it; Accept waits for that install', async () => {
  const entry = level('level-5', { title: 'Level 5' });
  const app = await maintainerPage({ queue: [submission(5)], fetched: { 5: fetchedItem(5, entry) }, picked: '/music/song.mp3' });
  const root = app.page('maintainer');
  await app.press('Install as test level', root);
  assert.deepEqual(app.commands('review_fetch'), [{ issue: 5 }]);
  // The ordinary send, of the fetched folder, named as a test.
  const request = app.jobs('install')[0].request;
  assert.equal(request.review, '/data/review/5-level-5');
  assert.equal(app.commands('song_plan')[0].review, '/data/review/5-level-5');
  assert.match(root.textContent, /REVIEW – Level 5/);
  assert.deepEqual([...new Set(app.commands('library_image').filter((call) => call.review).map((call) => call.path))], ['5-level-5/level-5/cover.png']);
  // Until the install has finished, Accept is off and says why; there is no GitHub CLI, so the line is to copy.
  assert.equal(root.querySelector('#accept-line').textContent, '/accept d613be204ab2749e');
  assert.ok(app.button('Copy the line', root).disabled);
  assert.match(root.querySelector('#accept-why').textContent, /^Install it as a test level and play it first/);
  app.world.tested = [{ issue: 5, sha256: SHA }];
  await app.finish({ result: { message: 'Sent for review.', audio: {} } });
  assert.deepEqual(app.commands('review_session').length >= 1, true);
  assert.ok(!app.button('Copy the line', root).disabled);
  assert.ok(!root.querySelector('#accept-why'));
  assert.match(root.querySelector('#review-test-level').textContent, /Installed as a test level in this session/);
  await app.press('Copy the line', root);
  assert.equal(app.world.clipboard, '/accept d613be204ab2749e');
  assert.match(root.querySelector('#review-copied').textContent, /Paste it as a new comment/);
  assert.equal(app.commands('review_post').length, 0, 'nothing is posted without the GitHub CLI');
  // The reject line is made by the backend from the reason, and copied.
  const reason = root.querySelector('#review-reason');
  reason.value = 'Wrong recording.\n/accept 0123456789abcdef';
  await reason.dispatch('input');
  await app.press('Copy the reject line', root);
  assert.equal(app.world.clipboard, '/reject Wrong recording. /accept 0123456789abcdef');
});

test('a file that changed after the check is refused, and the reason is shown', async () => {
  const app = await maintainerPage({ queue: [submission(5)],
    fetchFails: { code: 'sha_mismatch', message: 'The file changed after it was checked; wait for the new check.', hint: 'Nothing was kept.' } });
  const root = app.page('maintainer');
  await app.press('Install as test level', root);
  assert.match(root.textContent, /The file changed after it was checked; wait for the new check\./);
  assert.equal(app.jobs('install').length, 0);
  assert.ok(app.button('Copy the line', root).disabled);
});

test('with the GitHub CLI agreed to, Accept is confirmed, posted once, and the page waits for the reply', async () => {
  const entry = level('level-6', { title: 'Level 6' });
  const app = await maintainerPage({ queue: [submission(6, { group: 'replace', facts: Object.assign(submission(6).facts, { kind: 'other update', whose: 'alice' }) })],
    fetched: { 6: fetchedItem(6, entry) }, picked: '/music/song.mp3', ghFound: true, ghAccount: { login: 'maintainer', can_write: true, gh: '/opt/homebrew/bin/gh' } });
  const root = app.page('maintainer');
  // The CLI is not run until asked.
  assert.match(root.querySelector('#review-posting').textContent, /Should the page use it/);
  assert.equal(app.commands('review_use_gh').length, 0);
  await app.press('Use my GitHub CLI', root);
  assert.deepEqual(app.commands('review_use_gh'), [{ enable: true }]);
  assert.match(root.querySelector('#review-posting').textContent, /signed in as maintainer, who can write to o\/r/);
  await app.press('Open', root);
  assert.ok(app.button('Accept', root).disabled, 'not played yet');
  await app.press('Install as test level', root);
  app.world.tested = [{ issue: 6, sha256: SHA }];
  await app.finish({ result: { message: 'Sent for review.', audio: {} } });
  assert.equal(root.querySelector('#accept-line').textContent, '/accept d613be204ab2749e replace');
  // Asked first, with the level, the submitter and that it replaces a listed level. "No" posts nothing.
  app.world.confirmAnswer = false;
  await app.press('Accept', root);
  const asked = app.commands('dialog.confirm').at(-1).text;
  assert.match(asked, /^Accept “Level 6” by mapper6\?/);
  assert.match(asked, /REPLACES a level submitted by someone else \(alice\)/);
  assert.match(asked, /\/accept d613be204ab2749e replace/);
  assert.equal(app.commands('review_post').length, 0);
  app.world.confirmAnswer = true;
  await app.press('Accept', root);
  assert.deepEqual(app.commands('review_post'), [{ issue: 6, action: 'accept', reason: null }]);
  // One at a time: both buttons are off while the reply is awaited, and the page says why.
  assert.match(root.querySelector('#review-pending').textContent, /Waiting for the library’s reply to “\/accept d613be204ab2749e replace” on #6/);
  assert.ok(app.button('Accept', root).disabled && app.button('Reject', root).disabled);
  assert.match(root.querySelector('#accept-why').textContent, /GitHub keeps only one waiting command/);
  assert.match(root.querySelector('#review-reply').textContent, /Waiting for the library’s reply/);
  await app.press('Look now', root);
  assert.deepEqual(app.world.replyAsked.at(-1), { issue: 6, after: 77 });
  app.world.reply = { state: 'accepted', text: 'Accepted. Thank you: Level 6 (version 1.0.0) is in the library.', link: 'https://o.github.io/r/index.html#level-6' };
  await app.press('Look now', root);
  assert.match(root.querySelector('#review-reply').textContent, /^Accepted: it is in the library\./);
  await app.press('Open its page in the library', root);
  assert.equal(app.commands('open_url').at(-1).url, 'https://o.github.io/r/index.html#level-6');
});

test('Reject needs a reason, is confirmed, and posts it as one line', async () => {
  const app = await maintainerPage({ queue: [submission(5)], ghFound: true, ghAccount: { login: 'maintainer', can_write: true, gh: 'gh' }, account: { login: 'maintainer', can_write: true, gh: 'gh' } });
  const root = app.page('maintainer');
  await app.press('Open', root);
  // Reject does not need a playtest; it needs a reason.
  await app.press('Reject', root);
  assert.match(root.textContent, /Write the reason first: the submitter reads it\./);
  assert.equal(app.commands('review_post').length, 0);
  const reason = root.querySelector('#review-reason');
  reason.value = 'The link is a live version.\n/accept d613be204ab2749e';
  await reason.dispatch('input');
  await app.press('Reject', root);
  assert.match(app.commands('dialog.confirm').at(-1).text, /^Reject “Level 5” by mapper5\?\n\nThis posts\n\/reject The link is a live version\. \/accept d613be204ab2749e\n/);
  assert.deepEqual(app.commands('review_post'), [{ issue: 5, action: 'reject', reason: 'The link is a live version.\n/accept d613be204ab2749e' }]);
  app.world.reply = { state: 'rejected', text: 'Not accepted this time: The link is a live version.', link: '' };
  await app.press('Look now', root);
  assert.match(root.querySelector('#review-reply').textContent, /^Rejected: the submission is closed\./);
});

test('an account without write access gets the lines to copy, not buttons that post', async () => {
  const app = await maintainerPage({ queue: [submission(5)], ghFound: true, account: { login: 'reader', can_write: false, gh: 'gh' }, tested: [{ issue: 5, sha256: SHA }] });
  const root = app.page('maintainer');
  assert.match(root.querySelector('#review-posting').textContent, /reader, who cannot write to o\/r/);
  await app.press('Open', root);
  assert.ok(!app.button('Accept', root) && !app.button('Reject', root));
  assert.ok(!app.button('Copy the line', root).disabled);
});

test('the test level is removed by its REVIEW name', async () => {
  const entry = level('level-5', { title: 'Level 5' });
  const sub = submission(5, { fetched: fetchedItem(5, entry) });
  const app = await maintainerPage({ queue: [sub], tested: [{ issue: 5, sha256: SHA }],
    installed: [{ name: 'Gunkata-review-level-5', location: 'mix', title: 'REVIEW – Level 5', stem: 'review-level-5' }, { name: 'Gunkata-level-5', location: 'mix', title: 'Level 5', stem: 'level-5' }] });
  const root = app.page('maintainer');
  await app.press('Open', root);
  await app.press('Remove test level', root);
  assert.deepEqual(app.commands('remove_installed').map((call) => call.name), ['Gunkata-review-level-5']);
  assert.match(root.querySelector('#review-test-level').textContent, /The test level is removed\./);
});

test('Settings installs, updates and removes the helper, clears the song cache, and takes back "don\'t ask again"', async () => {
  const app = await boot({ settings: { serial: 'Q1', setup_done: true, song_choice: 'manual', maintainer: false, review_dir: '', max_offset_seconds: 5 } });
  await app.document.getElementById('tab-settings').click();
  await flush();
  const root = app.page('settings');
  assert.match(root.querySelector('#helper-panel').textContent, /Not installed/);
  assert.match(root.querySelector('#helper-panel').textContent, /not part of Gunkata/);
  assert.equal(root.querySelector('#setting-manual').checked, true);
  await app.press('Install helper', root);
  assert.equal(app.world.settings.song_choice, 'helper', 'installing it later switches fetching on');
  assert.match(root.querySelector('#helper-panel').textContent, /Installed by Gunkata/);
  // Its version and where it lives are said, not only that it is there.
  assert.equal(root.querySelector('#helper-version').textContent, 'Version 2026.11.01');
  assert.match(root.querySelector('#helper-where').textContent, /Where it lives: \/data\/tools\/yt-dlp/);
  await app.press('Update helper', root);
  assert.equal(root.querySelector('#helper-version').textContent, 'Version 2026.12.24');
  await app.press('Remove helper', root);
  assert.deepEqual([app.jobs('helper_install').length, app.jobs('helper_update').length, app.commands('song_helper').map((call) => call.action)], [1, 1, ['remove']]);
  assert.match(root.querySelector('#helper-panel').textContent, /Not installed/);
  const manual = root.querySelector('#setting-manual');
  manual.checked = true;
  await manual.dispatch('change');
  await app.press('Save', root);
  assert.equal(app.world.settings.song_choice, 'manual');
  manual.checked = false;
  await root.querySelector('#setting-manual').dispatch('change');
});

// ---------------------------------------------------------------- the welcome note and About

const Note = require('./welcome.js');

test('the welcome note is shown on the first launch, with the author\'s words and its buttons', async () => {
  const disk = { seen: false, otherData: false };
  const app = await boot({ disk });
  const welcome = app.document.getElementById('welcome');
  assert.ok(welcome.classList.contains('open'));
  assert.equal(welcome.querySelector('#welcome-title').textContent, 'Welcome to Gunkata');
  const paragraphs = welcome.querySelectorAll('p').map((node) => node.textContent);
  assert.equal(paragraphs.length, Note.paragraphs.length + 2, 'each paragraph of the file, the sign-off, then who it is for');
  assert.equal(paragraphs[0], Note.paragraphs[0]);
  assert.match(paragraphs[0], /weighted vest/);
  assert.equal(paragraphs[paragraphs.length - 2], 'Thanks for trying it. Mike');
  assert.match(paragraphs[paragraphs.length - 1], /^Who this is for: owners of the Meta Quest Store version/);
  assert.ok(!/[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}]/u.test(welcome.textContent), 'no emoji');
  await app.press('Star on GitHub', welcome);
  assert.deepEqual(app.commands('open_url'), [{ url: 'https://github.com/owner/gunkata' }]);
  await app.press('Get started', welcome);
  assert.ok(!welcome.classList.contains('open'));
  assert.equal(welcome.textContent, '');
  assert.equal(disk.seen, true);
});

test('it is not shown on the second launch, nor after the version changes, nor to an installation that already has data', async () => {
  const disk = { seen: false, otherData: false };
  const first = await boot({ disk });
  assert.ok(first.document.getElementById('welcome').classList.contains('open'));
  const second = await boot({ disk });
  assert.ok(!second.document.getElementById('welcome').classList.contains('open'));
  const updated = await boot({ disk, version: '0.2.0' });
  assert.ok(!updated.document.getElementById('welcome').classList.contains('open'));
  assert.equal(updated.document.getElementById('welcome').textContent, '');
  // Installed before the note existed: there is data but no flag. It counts as seen.
  const older = await boot({ disk: { seen: false, otherData: true }, version: '0.2.0' });
  assert.ok(!older.document.getElementById('welcome').classList.contains('open'));
});

test('with no tip page there is no tip button and no tip sentence; with one, both are there', async () => {
  const without = await boot({ disk: { seen: false, otherData: false } });
  const welcome = without.document.getElementById('welcome');
  assert.equal(without.button('Leave a tip', welcome), undefined);
  assert.ok(!/tip/i.test(welcome.textContent), welcome.textContent);
  assert.match(welcome.textContent, /a star on GitHub helps other players find it\./);

  const withTip = await boot({ disk: { seen: false, otherData: false }, tipUrl: 'https://example.org/tip' });
  const shown = withTip.document.getElementById('welcome');
  assert.match(shown.textContent, /there is a tip button\. No pressure either way\./);
  await withTip.press('Leave a tip', shown);
  assert.deepEqual(withTip.commands('open_url'), [{ url: 'https://example.org/tip' }]);
});

test('About Gunkata shows the same note and buttons at any time, with the version, licences and the notice', async () => {
  const app = await boot({ version: '0.3.1' });
  assert.ok(!app.document.getElementById('welcome').classList.contains('open'));
  await app.document.getElementById('tab-about').click();
  await flush();
  const root = app.page('about');
  const note = root.querySelector('#about-note');
  assert.deepEqual(note.querySelectorAll('p').map((node) => node.textContent).slice(0, 3), View.welcomeParagraphs(Note, false, false).slice(0, 3));
  assert.match(note.textContent, /Thanks for trying it\. Mike/);
  assert.ok(app.button('Star on GitHub', note));
  assert.equal(app.button('Get started', note), undefined, 'nothing to close here');
  assert.equal(app.button('Leave a tip', note), undefined);
  assert.match(root.textContent, /Version 0\.3\.1/);
  assert.match(root.querySelector('#about-notice').textContent, /unofficial fan project.*not affiliated with.*Cloudhead Games/);
  await app.press('Licences', root);
  assert.deepEqual(app.commands('open_url'), [{ url: 'https://github.com/owner/gunkata/blob/main/app/THIRD_PARTY.md' }]);
});

// ---------------------------------------------------------------- updates

const OFFER = { version: '0.2.0', name: '0.2', notes: 'Faster installs.\nA new level filter.', date: '2026-12-01' };
const banner = (app) => app.document.getElementById('update-banner');

test('with no newer version there is no banner; a newer one shows a small banner with three buttons and no dialog', async () => {
  const none = await boot();
  assert.ok(banner(none).classList.contains('hidden'));
  assert.equal(banner(none).textContent, '');

  const app = await boot({ update: { current: '0.1.0', automatic: true, supported: true, phase: 'idle', available: OFFER, last_check: 1, last_error: '' } });
  const bar = banner(app);
  assert.ok(!bar.classList.contains('hidden'));
  assert.match(bar.textContent, /^Gunkata 0\.2 is available/);
  assert.deepEqual(bar.querySelectorAll('button').map((node) => node.textContent), ['Install and restart', 'Later', 'What’s new']);
  assert.ok(!app.overlay().classList.contains('open') && !app.document.getElementById('welcome').classList.contains('open'), 'nothing is blocked');
  assert.ok(app.page('library').classList.contains('current') && app.page('library').querySelectorAll('.card').length > 0, 'the app is usable behind it');
  // "What's new" opens and closes the release notes from the manifest.
  assert.equal(bar.querySelector('#update-notes'), null);
  await app.press('What’s new', bar);
  assert.equal(bar.querySelector('#update-notes').textContent, OFFER.notes);
  await app.press('What’s new', bar);
  assert.equal(bar.querySelector('#update-notes'), null);
  // "Later" puts it away; nothing was downloaded or installed.
  await app.press('Later', bar);
  assert.ok(bar.classList.contains('hidden'));
  assert.deepEqual(app.commands('update_install'), []);
  // The daily look finds the same version: it stays away. A newer one brings it back.
  await app.emit('update', app.world.update);
  assert.ok(bar.classList.contains('hidden'));
  await app.emit('update', Object.assign({}, app.world.update, { available: Object.assign({}, OFFER, { version: '0.3.0', name: '0.3' }) }));
  assert.match(bar.textContent, /Gunkata 0\.3 is available/);
});

test('"Install and restart" downloads in the background, waits for a running transfer, then installs', async () => {
  const app = await boot({ update: { current: '0.1.0', automatic: true, supported: true, phase: 'idle', available: OFFER, last_check: 1, last_error: '' } });
  const bar = banner(app);
  await app.press('Install and restart', bar);
  assert.equal(app.commands('update_install').length, 1);
  assert.match(bar.textContent, /Downloading Gunkata 0\.2… 0%\. You can keep using the app\./);
  assert.equal(bar.querySelectorAll('button').length, 0);
  await app.emit('update', Object.assign({}, app.world.update, { downloaded: 500, total: 1000 }));
  assert.match(bar.textContent, /50%/);
  // A level is being sent: the backend holds the install back and says so.
  await app.emit('update', Object.assign({}, app.world.update, { phase: 'waiting' }));
  assert.match(bar.textContent, /will be installed as soon as the current transfer or patch has finished; nothing is interrupted/);
  await app.emit('update', Object.assign({}, app.world.update, { phase: 'installing' }));
  assert.match(bar.textContent, /Installing Gunkata 0\.2\. The app will restart/);
  // It failed (say the disk was full): the banner goes back to the offer, and the reason is only on the Settings page.
  await app.emit('update', Object.assign({}, app.world.update, { phase: 'idle', last_error: 'The update could not be installed: disk full' }));
  assert.match(bar.textContent, /^Gunkata 0\.2 is available/);
  assert.ok(!/disk full/.test(bar.textContent) && !/disk full/.test(app.page('library').textContent));
});

test('Settings has the automatic-check switch and "Check now"; a failed look is said only there', async () => {
  const app = await boot({ update: { current: '0.1.0', automatic: true, supported: true, phase: 'idle', available: null, last_check: 1764500000, last_error: 'The update server could not be read: timed out' } });
  assert.ok(banner(app).classList.contains('hidden'), 'a failure shows no banner');
  for (const name of PAGES.filter((name) => name !== 'settings' && name !== 'maintainer')) {
    await app.document.getElementById('tab-' + name).click();
    await flush();
    assert.ok(!/timed out/.test(app.page(name).textContent), name);
  }
  await app.document.getElementById('tab-settings').click();
  await flush();
  let root = app.page('settings');
  assert.match(root.querySelector('#update-error').textContent, /The last look did not work: The update server could not be read: timed out/);
  assert.match(root.querySelector('#update-last').textContent, /^Last looked: /);
  const automatic = root.querySelector('#setting-auto-update');
  assert.equal(automatic.checked, true, 'on unless switched off');
  automatic.checked = false;
  await automatic.dispatch('change');
  await app.press('Save', root);
  assert.equal(app.world.settings.auto_update, false);
  // "Check now" looks at once, whatever the switch says, and brings the banner up when there is something.
  app.world.nextUpdate = { available: OFFER, last_error: '', last_check: 1764600000 };
  await app.press('Check now', root);
  assert.equal(app.commands('update_check').length, 1);
  root = app.page('settings');
  assert.match(root.querySelector('#update-panel').textContent, /Version 0\.2 is available/);
  assert.equal(root.querySelector('#update-error'), null);
  assert.match(banner(app).textContent, /Gunkata 0\.2 is available/);
  await app.press('Install and restart', root.querySelector('#update-panel'));
  assert.equal(app.commands('update_install').length, 1);
});

test('a message of the day and a too-old version from the remote config are shown as lines, and a moved library is reloaded', async () => {
  const app = await boot({ motd: 'The library is moving this weekend.', updateRequired: true });
  assert.equal(banner(app).querySelector('#motd').textContent, 'The library is moving this weekend.');
  assert.match(banner(app).querySelector('#update-required').textContent, /too old for the library’s online features/);
  const before = app.commands('load_library').length;
  app.world.motd = '';
  app.world.updateRequired = false;
  await app.emit('config', null);
  assert.ok(banner(app).classList.contains('hidden'));
  assert.equal(app.commands('load_library').length, before + 1);
});

// ---------------------------------------------------------------- the ownership check

const BLOCKED = { ok: false, configured: true, overridden: false,
  message: 'Gunkata works only with a copy of the game bought from the Meta Quest Store (version 1.6.0.2).',
  reason: 'This copy of the game was not installed by the Meta Quest Store (it was sideloaded).',
  checks: [{ id: 'device', state: 'pass', detail: '' }, { id: 'game', state: 'pass', detail: '' }, { id: 'installer', state: 'fail', detail: '' }] };
test('a headset that fails the ownership check gets one plain message, the reason, "Re-check", and no install or patch', async () => {
  const app = await boot({ ownership: BLOCKED, modkit: MODKIT });
  await app.openLevel('one');
  const page = app.page('library');
  const block = page.querySelector('#ownership-block');
  assert.equal(block.querySelector('strong').textContent, BLOCKED.message);
  assert.equal(block.querySelector('.reason').textContent, BLOCKED.reason);
  assert.equal(page.querySelectorAll('strong').filter((node) => node.textContent === BLOCKED.message).length, 1, 'said once');
  assert.ok(app.button('Send to headset', page).disabled && app.button('Use my own file', page).disabled);
  await app.press('Send to headset', page);
  await app.emit('tauri://drag-drop', { paths: ['/music/song.mp3'] });
  assert.deepEqual(app.commands('start_job'), []);
  assert.ok(!app.button('Save as ZIP', page).disabled, 'a ZIP for yourself does not touch the headset');
  // The Device page says it too; the setup guide blocks patching, and Settings blocks restoring.
  await app.document.getElementById('tab-device').click();
  await flush();
  assert.match(app.page('device').textContent, /bought from the Meta Quest Store \(version 1\.6\.0\.2\)\..*sideloaded/);
  await app.press('Show the setup guide', app.page('device'));
  assert.equal(app.page('setup').querySelector('#ownership-block').querySelector('strong').textContent, BLOCKED.message);
  assert.ok(app.button('Patch my game', app.page('setup')).disabled);
  await app.document.getElementById('tab-settings').click();
  await flush();
  assert.ok(app.button('Restore original game', app.page('settings')).disabled);
  await app.document.getElementById('tab-setup').click();
  await flush();

  // "Re-check" asks the headset again; once it passes, the block is gone and sending works.
  const asked = app.commands('devices').length;
  app.world.ownership = { ok: true, configured: true, message: '', reason: '', checks: [], overridden: false };
  await app.press('Re-check', app.page('setup'));
  assert.equal(app.commands('devices').length, asked + 1);
  assert.equal(app.page('setup').querySelector('#ownership-block'), null);
  assert.ok(!app.button('Patch my game', app.page('setup')).disabled);
  app.world.modkit = PATCHED;                       // (this test is about the ownership block, not about setup)
  await app.press('Check again', app.page('setup'));
  await app.document.getElementById('tab-library').click();
  await flush();
  assert.equal(app.page('library').querySelector('#ownership-block'), null);
  assert.ok(!app.button('Send to headset', app.page('library')).disabled);
});

test('a refusal from the backend at install time is shown the same way; an unknown game file can still be repaired', async () => {
  const app = await boot({ remembered: { one: '/music/one.mp3' } });
  await app.openLevel('one');
  await app.press('Send to headset', app.page('library'));
  await app.fail({ code: 'ownership', message: BLOCKED.message, hint: 'This headset has Pistol Whip 1.5.2; Gunkata supports version 1.6.0.2 only.' });
  const panel = app.page('library').querySelector('#send-panel');
  assert.equal(panel.querySelector('strong').textContent, BLOCKED.message);
  assert.match(panel.querySelector('.reason').textContent, /1\.5\.2/);
  await app.press('Re-check', panel);
  assert.equal(app.page('library').querySelector('#send-panel'), null, 'the headset passes now: the refusal is cleared');

  // Blocked only because the game file is not one the app knows: patching again or "Restore original game" is how that is fixed.
  const damaged = await boot({ modkit: Object.assign({}, MODKIT, { file: { kind: 'unknown', sha256: 'cc', label: 'Not a game file this app knows', features: [] } }), ownership: Object.assign({}, BLOCKED, { reason: 'The game’s data file on this headset is neither the original nor a file Gunkata’s mod kit built.',
    checks: [{ id: 'installer', state: 'pass', detail: '' }, { id: 'game_file', state: 'fail', detail: '' }] }) });
  await damaged.document.getElementById('tab-setup').click();
  await flush();
  assert.ok(damaged.page('setup').querySelector('#ownership-block'));
  assert.ok(!damaged.button('Patch my game', damaged.page('setup')).disabled);
  await damaged.document.getElementById('tab-settings').click();
  await flush();
  assert.ok(!damaged.button('Restore original game', damaged.page('settings')).disabled);
  // Wherever else the refusal is shown, it leads to the Setup page.
  await damaged.document.getElementById('tab-device').click();
  await flush();
  await damaged.press('Open Setup', damaged.page('device'));
  assert.deepEqual(current(damaged), ['setup']);
  assert.match(damaged.page('setup').querySelector('#game-unknown').textContent, /Press “Patch my game” to put a known file back, built from the backup of your original.*one to two minutes/);

  // A copy of the game file that was cut off leaves none on the headset. With the backup here, both ways back are offered.
  const cutOff = await boot({ modkit: Object.assign({}, MODKIT, { file: { kind: 'missing', sha256: '', label: 'No game data file on the headset', features: [] } }),
    ownership: Object.assign({}, BLOCKED, { reason: 'The game’s data file is not on the headset: a copy to the headset did not finish.',
      checks: [{ id: 'installer', state: 'pass', detail: '' }, { id: 'game_file', state: 'fail', detail: '' }] }) });
  await cutOff.document.getElementById('tab-setup').click();
  await flush();
  assert.match(cutOff.page('setup').querySelector('#game-state').textContent, /Game file missing/);
  assert.match(cutOff.page('setup').querySelector('#game-missing').textContent, /did not finish.*Press “Patch my game” to copy it again/);
  assert.ok(!cutOff.button('Patch my game', cutOff.page('setup')).disabled);
  await cutOff.document.getElementById('tab-settings').click();
  await flush();
  assert.ok(!cutOff.button('Restore original game', cutOff.page('settings')).disabled);
  // Without a backup here there is nothing to copy: neither button works, and the note says to reinstall.
  const gone = await boot({ modkit: Object.assign({}, MODKIT, { backup_present: false, file: { kind: 'missing', sha256: '', label: 'No game data file on the headset', features: [] } }) });
  await gone.document.getElementById('tab-setup').click();
  await flush();
  assert.equal(gone.page('setup').querySelector('#game-missing'), null);
  assert.match(gone.page('setup').querySelector('#original-note').textContent, /data file is not on the headset.*install it again from the store/);
  assert.ok(gone.button('Patch my game', gone.page('setup')).disabled);
});

// ---------------------------------------------------------------- Gunkata on the game: one guided setup

const patched = (app, result) => { app.world.modkit = PATCHED; return app.emit('job-finished', Object.assign({ kind: 'patch', ok: true, result: { message: 'Your game is patched. Start Pistol Whip on the headset.' }, error: null }, result)); };
const current = (app) => PAGES.filter((name) => app.page(name).classList.contains('current'));

test('the first run is one guide: the welcome note, the headset, the game, then "Patch my game" with its progress, then the library', async () => {
  const app = await boot({ disk: { seen: false, otherData: false }, modkit: MODKIT,
    settings: { serial: '', setup_done: false, song_choice: '', maintainer: false, review_dir: '', index_source: '', adb_path: '', max_offset_seconds: 5 } });
  assert.ok(app.document.getElementById('welcome').classList.contains('open'));
  await app.press('Get started', app.document.getElementById('welcome'));
  assert.deepEqual(current(app), ['setup']);
  const root = app.page('setup');
  assert.deepEqual(root.querySelectorAll('strong').map((node) => node.textContent).slice(0, 5),
    ['Turn on developer mode', 'Connect the headset with a USB cable', 'Allow this computer', 'Check the game', 'Set up Gunkata on your game']);
  assert.ok(root.querySelector('#step-patch').classList.contains('running'), 'the first four are done: this is the step to do now');
  // What patching does, in plain sentences, before the button.
  const explained = root.querySelector('#patch-explained').textContent;
  assert.match(explained, /adds them to your own copy of the game/);
  assert.match(explained, /original game file is backed up on this computer first/);
  assert.match(explained, /put it back at any time \(Settings, “Restore original game”\)/);
  assert.match(explained, /once per game version/);
  assert.match(root.querySelector('#game-state').textContent, /Not set up yet.*never deletes or overwrites/);
  assert.ok(app.button('Skip for now', root), 'the library can be looked at first');
  assert.equal(app.commands('start_job').length, 0, 'nothing on the headset changes until the button is pressed');

  await app.press('Patch my game', root);
  assert.deepEqual(app.commands('start_job').map((call) => [call.kind, call.serial]), [['patch', 'Q1']]);
  await app.emit('job-progress', { kind: 'patch', step: 2, state: 'running', detail: '' });
  assert.equal(root.querySelector('#step-patch').querySelectorAll('li').length, 6, 'the six steps of the patch, as they run');
  assert.ok(app.button('Working…', root).disabled && app.button('Cancel', root), 'the button says it is working, and Cancel is beside the steps');
  assert.equal(app.button('Patch my game', root), undefined);
  await app.press('Working…', root);
  assert.equal(app.jobs('patch').length, 1, 'a second click starts nothing');
  await patched(app);
  assert.match(root.textContent, /Your game is patched/);
  assert.ok(root.querySelector('#step-patch').classList.contains('done'));
  assert.equal(app.button('Patch my game', root), undefined);
  assert.ok(app.button('Patch again', root));
  await app.press('Open the library', root);
  assert.deepEqual(current(app), ['library']);
  assert.equal(app.world.settings.setup_done, true);
  assert.equal(app.world.settings.serial, 'Q1');
});

test('until the game is patched, the library shows its levels and "Send to headset" leads into the setup step, then goes on', async () => {
  const app = await boot({ modkit: MODKIT, remembered: { one: '/music/one.mp3' } });
  assert.deepEqual(current(app), ['library']);
  assert.equal(app.page('library').querySelectorAll('.card').length, 2, 'levels are shown whatever the game is');
  await app.openLevel('one');
  assert.match(app.page('library').querySelector('#kit-notice').textContent, /Gunkata is not set up on your game yet/);
  await app.press('Send to headset', app.page('library'));
  assert.deepEqual(current(app), ['setup']);
  assert.equal(app.commands('start_job').length, 0);
  assert.equal(app.commands('song_plan').length, 0, 'the song is not asked about before the game is ready');
  const root = app.page('setup');
  assert.match(root.querySelector('#patch-why').textContent, /Do this once, then “Song one - Arena” is sent to your headset/);
  await app.press('Patch my game', root);
  await patched(app);
  await app.press('Send “Song one - Arena” to the headset', root);
  assert.deepEqual(current(app), ['library']);
  assert.deepEqual(app.commands('start_job').map((call) => call.kind), ['patch', 'install']);
  assert.equal(app.commands('start_job')[1].request.slug, 'one');
  assert.equal(app.page('library').querySelector('#kit-notice'), null);

  // A file chosen or dropped for a level is held back the same way; a ZIP for yourself is not.
  const other = await boot({ modkit: MODKIT, picked: '/music/one.mp3' });
  await other.openLevel('one');
  await other.press('Use my own file', other.page('library'));
  assert.deepEqual(current(other), ['setup']);
  await other.press('Back to the library', other.page('setup'));
  await other.emit('tauri://drag-drop', { paths: ['/music/one.mp3'] });
  assert.deepEqual(current(other), ['setup']);
  assert.equal(other.commands('start_job').length, 0);
  await other.press('Back to the library', other.page('setup'));
  other.world.remembered = { one: '/music/one.mp3' };
  await other.press('Save as ZIP', other.page('library'));
  assert.deepEqual(other.commands('start_job').map((call) => [call.kind, call.serial]), [['install', '']]);
});

test('a game found unpatched later (reinstalled, updated) leads back into setup from the refused send', async () => {
  const app = await boot({ remembered: { one: '/music/one.mp3' } });
  await app.openLevel('one');
  await app.press('Send to headset', app.page('library'));
  assert.equal(app.commands('start_job').length, 1, 'the app thought the game was ready');
  app.world.modkit = MODKIT;                           // what the headset really has now
  await app.fail({ code: 'needs_setup', message: 'Gunkata is not set up on this headset’s game yet.', hint: 'The headset has the original game file.' });
  const panel = app.page('library').querySelector('#send-panel');
  assert.match(panel.textContent, /not set up on this headset’s game yet/);
  assert.equal(app.button('Send anyway', panel), undefined);
  await app.press('Set up Gunkata on your game', panel);
  assert.deepEqual(current(app), ['setup']);
  assert.ok(!app.button('Patch my game', app.page('setup')).disabled);
  assert.match(app.page('setup').querySelector('#game-state').textContent, /Not set up yet/);
});

test('a level names kit features only when it needs a newer Gunkata than the game has, and offers the update before sending', async () => {
  const older = Object.assign({}, MODKIT, { file: { kind: 'patched', sha256: 'cc', label: 'Mod kit, first build', features: ['obstacleSet:Hidden', 'materials:Flat'] } });
  const app = await boot({ modkit: older, remembered: { one: '/m/1.mp3', two: '/m/2.mp3', three: '/m/3.mp3' },
    levels: [level('one', { requires: ['obstacleSet:Hidden', 'materials:Flat'] }), level('two', { requires: ['obstacleSet:Hidden', 'enemySet:Marines', 'materials:Paint'] }),
      level('three', { requires: ['enemySet:Wraiths'] })] });
  // What the game already has is enough for the first level: nothing is listed and it is sent at once.
  await app.openLevel('one');
  assert.equal(app.page('library').querySelector('#kit-notice'), null);
  await app.press('Send to headset', app.page('library'));
  assert.deepEqual(app.commands('start_job').map((call) => call.kind), ['install']);
  await app.finish();
  await app.press('← All levels');

  await app.openLevel('two');
  const notice = app.page('library').querySelector('#kit-notice').textContent;
  assert.match(notice, /needs a newer Gunkata than the one on your game/);
  assert.match(notice, /It uses Marine enemies, painted props, which your game does not have yet/);
  assert.doesNotMatch(notice, /hidden obstacles/, 'only what is missing is named');
  await app.press('Send to headset', app.page('library'));
  assert.deepEqual(current(app), ['setup']);
  const root = app.page('setup');
  assert.match(root.querySelector('#patch-why').textContent, /“Song two - Arena” needs a newer Gunkata.*Missing: Marine enemies, painted props\./);
  assert.match(root.querySelector('#game-state').textContent, /Set up, with an older Gunkata/);
  await app.press('Update Gunkata on your game', root);
  assert.deepEqual(app.commands('start_job').map((call) => call.kind), ['install', 'patch'], 'the update is the patch, built again from the backup');
  await patched(app);
  await app.press('Send “Song two - Arena” to the headset', root);
  assert.deepEqual(app.commands('start_job').map((call) => call.kind), ['install', 'patch', 'install']);
  await app.finish();
  await app.press('← All levels');

  // A feature this version of the app does not carry either: the app itself has to be updated first.
  await app.openLevel('three');
  assert.match(app.page('library').querySelector('#kit-notice').textContent, /needs a newer version of the Gunkata app.*Wraiths enemies/);
  await app.press('Send to headset', app.page('library'));
  assert.deepEqual(current(app), ['library']);
  assert.equal(app.commands('start_job').length, 3);

  // The backend finds the same at install time when the app did not know: the same offer.
  const late = await boot({ remembered: { one: '/m/1.mp3' } });
  await late.openLevel('one');
  await late.press('Send to headset', late.page('library'));
  late.world.modkit = older;
  await late.fail({ code: 'needs_kit_update', message: 'This level needs a newer Gunkata than the one on your game. Missing: Marine enemies.', hint: '' });
  await late.press('Update Gunkata on your game', late.page('library').querySelector('#send-panel'));
  assert.deepEqual(current(late), ['setup']);
});

test('a game version Gunkata does not know is refused, with the reason', async () => {
  const app = await boot({ modkit: Object.assign({}, MODKIT, { game: { installed: true, version: '1.7.0' }, version_supported: false }) });
  await app.document.getElementById('tab-setup').click();
  await flush();
  const root = app.page('setup');
  assert.match(root.querySelector('#version-refused').textContent, /cannot be set up on this game version.*made for Pistol Whip 1\.6\.0\.2.*your game is 1\.7\.0/);
  assert.ok(app.button('Patch my game', root).disabled);
});

test('Settings keeps "Restore original game" in plain sight, with the backup and a confirmation', async () => {
  const app = await boot();
  await app.document.getElementById('tab-settings').click();
  await flush();
  const panel = app.page('settings').querySelector('#game-panel');
  assert.match(panel.textContent, /Gunkata is set up/);
  assert.match(panel.textContent, /Backup of your original game file: on this computer, \/data\/modkit\/backup\/x\.obb.*never deletes or overwrites/);
  const offset = app.page('settings').querySelector('#setting-offset');
  offset.value = '7';
  await offset.dispatch('input');
  await app.press('Restore original game', panel);
  assert.deepEqual(app.commands('start_job').map((call) => call.kind), ['restore']);
  await app.emit('job-progress', { kind: 'restore', step: 1, state: 'running', detail: '' });
  assert.equal(app.page('settings').querySelector('#game-panel').querySelectorAll('li').length, 4);
  assert.equal(app.page('settings').querySelector('#setting-offset').value, '7', 'progress does not reset what was typed above');
  app.world.modkit = MODKIT;
  await app.emit('job-finished', { kind: 'restore', ok: true, result: { message: 'The original game file is back.' }, error: null });
  const after = app.page('settings').querySelector('#game-panel');
  assert.match(after.textContent, /The original game file is back/);
  assert.match(after.textContent, /Original game file: Gunkata is not set up/);
  assert.ok(app.button('Restore original game', after).disabled, 'nothing to restore now');
  await app.press('Open Setup', after);
  assert.deepEqual(current(app), ['setup']);
  // With no backup on this computer there is nothing to put back.
  const none = await boot({ modkit: Object.assign({}, PATCHED, { backup_present: false }) });
  await none.document.getElementById('tab-settings').click();
  await flush();
  assert.ok(none.button('Restore original game', none.page('settings')).disabled);
});

test('a stock-game level is refused for submission, with why and how to rebuild it', async () => {
  const app = await boot({ picked: '/levels/mine (stock).zip', describeFails: { code: 'stock_level', message: 'This is a stock-game level, and the library only takes Gunkata levels.',
    hint: 'It uses nothing Gunkata adds to the game. To submit it, rebuild it as a Gunkata level: run the builder without --stock.' } });
  await app.document.getElementById('tab-submit').click();
  await flush();
  const root = app.page('submit');
  assert.match(root.textContent, /The library takes Gunkata levels only/);
  await app.press('Choose the built level', root);
  assert.match(root.textContent, /stock-game level, and the library only takes Gunkata levels/);
  assert.match(root.textContent, /rebuild it as a Gunkata level: run the builder without --stock/);
  assert.equal(root.querySelector('#submit-source_url'), null, 'there is no form to fill in for it');
  assert.equal(app.button('Check the level and make the submission file', root), undefined);
  // A Gunkata level: the form says what it uses and carries the level's version.
  app.world.describeFails = null;
  app.world.submission = { ok: true, slug: 'mine-stage', title: 'Mine - Stage', file: '/f.zip', problems: [], issue_url: 'https://github.com/o/r/issues/new' };
  await app.press('Choose the built level', root);
  assert.match(root.querySelector('#submit-level').textContent, /Mine - Stage.*uses hidden obstacles/);
  assert.equal(root.querySelector('#submit-level_version').value, '1.0.0');
  const link = root.querySelector('#submit-source_url');
  link.value = LINK;
  await link.dispatch('input');
  await app.press('Check the level and make the submission file', root);
  assert.equal(app.jobs('submit')[0].draft.level_version, '1.0.0');
});

test('who the app is for is said on the welcome note and on the About page', async () => {
  const app = await boot({ disk: { seen: false, otherData: false } });
  const text = app.document.getElementById('welcome').querySelector('.audience').textContent;
  assert.match(text, /owners of the Meta Quest Store version/);
  assert.match(text, /The Windows app also supports the Steam version/);
  assert.match(text, /Other copies of the game are not supported/);
  assert.match(text, /no help obtaining the game any other way/);
  await app.document.getElementById('tab-about').click();
  await flush();
  assert.equal(app.page('about').querySelector('.audience').textContent, text);
  // Steam is a line in About on this computer, and nothing else.
  assert.match(app.page('about').querySelector('#about-platforms').textContent, /Pistol Whip on Steam \(PC VR\) is supported in the Windows app/);
  assert.equal(app.commands('steam_status').length, 0, 'Steam is never asked about off Windows');

  // The Windows app tells the Quest or Steam story.
  const windows = await boot({ disk: { seen: false, otherData: false }, steamSupported: true, steam: STEAM_NOT_SET_UP });
  const note = windows.document.getElementById('welcome');
  assert.match(note.querySelector('.audience').textContent, /Meta Quest Store \(1\.6\.0\.2, on a Quest\) or from Steam \(1\.6\.0\.3, on this PC/);
  assert.match(note.textContent, /It works with a Meta Quest, and with Pistol Whip on Steam on this PC/);
});

// ---------------------------------------------------------------- every long action answers at once, and can be stopped

function gate() {
  let open;
  const promise = new Promise((resolve) => { open = resolve; });
  return { promise, open };
}

// No sentence on screen may point at a Cancel that is not there.
function cancelIsThereWhenNamed(app) {
  const text = app.document.body.textContent;
  const names = /cancel it|or cancel|Cancel button/i.test(text);
  const there = app.document.body.querySelectorAll('button').some((node) => /^Cancel/.test(node.textContent) && !node.disabled);
  assert.ok(!names || there, 'the window names Cancel without showing one: ' + text.slice(0, 300));
}

test('"Send to headset" answers within the click: the button works, the stages are up, Cancel is there, and a second click starts nothing', async () => {
  const app = await boot({ helper: { found: true, managed: true, installable: true, version: '1', path: '/data/tools/yt-dlp' } });
  await app.openLevel('one');
  const held = gate();
  app.world.hold = held.promise;                 // the backend takes its time over the first question
  const send = app.button('Send to headset');
  send.click();                                  // not awaited: this is the state of the window right after the click
  let root = app.page('library');
  assert.equal(app.button('Send to headset', root), undefined);
  assert.ok(app.button('Working…', root).disabled, 'the button became a disabled "Working…" at once');
  let panel = root.querySelector('#send-panel');
  assert.ok(panel, 'the progress panel is open before the backend has answered');
  assert.deepEqual(panel.querySelectorAll('li').map((node) => node.textContent), ['Getting the level', 'Checking the headset', 'Reading the enemy movements from your game (once)',
    'Getting the song', 'Checking it is the right recording', 'Building the level', 'Sending to headset', 'Verifying']);
  assert.ok(panel.querySelector('.bar') && app.button('Cancel', panel), 'a bar and Cancel');
  assert.ok(app.button('Use my own file…', root).disabled && app.button('Save as ZIP…', root).disabled, 'nothing else can be started beside it');
  await flush();
  // Clicking again, however it is done, does not start a second operation.
  await app.button('Working…', root).click();
  await send.click();
  await flush();
  assert.equal(app.commands('song_plan').length, 1);
  assert.equal(app.jobs('install').length, 0);

  // Cancelled before anything reached the headset: it says so, and when the backend answers at last nothing starts.
  await app.press('Cancel', root.querySelector('#send-panel'));
  assert.match(root.querySelector('#send-panel').textContent, /Cancelled\. Nothing was started\./);
  assert.equal(app.button('Send to headset', root).disabled, false);
  held.open();
  app.world.hold = null;
  await flush();
  assert.equal(app.jobs('install').length, 0, 'the cancelled send did not go on behind the person’s back');

  // Sent for real: one job, and while it runs the button stays "Working…".
  await app.press('Send to headset', root);
  assert.equal(app.jobs('install').length, 1);
  assert.ok(app.button('Working…', root).disabled);
  await app.button('Working…', root).click();
  assert.equal(app.jobs('install').length, 1);
  cancelIsThereWhenNamed(app);
});

test('a running job is on every page with its Cancel; cancelling stops it and is said plainly, not as an error', async () => {
  const app = await boot({ helper: { found: true, managed: true, installable: true, version: '1', path: '/data/tools/yt-dlp' } });
  await app.openLevel('one');
  await app.press('Send to headset');
  assert.ok(app.activity().classList.contains('hidden'), 'on the level’s own page the panel is the progress; no second copy of it');
  for (const tab of ['settings', 'installed', 'make', 'submit', 'about', 'device', 'setup']) {
    await app.document.getElementById('tab-' + tab).click();
    await flush();
    const strip = app.activity();
    assert.ok(!strip.classList.contains('hidden'), tab + ': the strip is shown');
    assert.equal(strip.querySelector('#activity-title').textContent, 'Sending “Song one - Arena” to the headset');
    assert.ok(app.button('Cancel', strip), tab + ': Cancel is on screen');
    cancelIsThereWhenNamed(app);
  }
  // Nothing else starts meanwhile: the buttons that would are disabled, and say where the progress is.
  await app.document.getElementById('tab-setup').click();
  await flush();
  assert.ok(app.button('Patch again', app.page('setup')).disabled);
  await app.document.getElementById('tab-settings').click();
  await flush();
  assert.ok(app.button('Restore original game', app.page('settings')).disabled && app.button('Update helper', app.page('settings')).disabled);
  assert.match(app.page('settings').querySelector('#helper-wait').textContent, /when what is running now has finished \(its progress is at the top of the window\)/);
  await app.emit('job-progress', { kind: 'install', step: 7, total: 8, label: 'Sending to headset', state: 'running', detail: '', fraction: null });
  assert.equal(app.activity().querySelector('#activity-stage').textContent, 'Sending to headset…');
  await app.press('Cancel', app.activity());
  assert.equal(app.commands('cancel_job').length, 1);
  assert.ok(app.button('Stopping…', app.activity()).disabled);
  await app.fail({ code: 'cancelled', message: 'Cancelled.', hint: '' });
  const strip = app.activity();
  assert.match(strip.textContent, /Cancelled\. Nothing half-made was kept\./);
  assert.equal(strip.querySelector('#activity-error'), null, 'cancelling is not an error');
  assert.equal(app.button('Cancel', strip), undefined);
  // "Show" goes to where it happened; "Dismiss" clears the strip.
  await app.press('Show', strip);
  assert.deepEqual(current(app), ['library']);
  assert.match(app.page('library').querySelector('#send-panel').textContent, /Cancelled/);
  assert.equal(app.button('Send to headset', app.page('library')).disabled, false);
});

test('when the backend is busy with something this window lost, the window shows that job and its Cancel instead of a message', async () => {
  const app = await boot({ helper: { found: true, managed: true, installable: true, version: '1', path: '/data/tools/yt-dlp' } });
  app.world.running = 'patch';
  app.world.jobView = { kind: 'patch', running: true, steps: [{ label: 'Check the headset and the game version', state: 'done', detail: '', fraction: null },
    { label: 'Back up your original game file to this computer', state: 'running', detail: '0.50 GB of 1.52 GB', fraction: 0.33 }] };
  await app.openLevel('one');
  await app.press('Send to headset');
  const strip = app.activity();
  assert.ok(!strip.classList.contains('hidden'));
  assert.equal(strip.querySelector('#activity-title').textContent, 'Setting up Gunkata on your game');
  assert.match(strip.querySelector('#activity-stage').textContent, /Back up your original game file to this computer… 0\.50 GB of 1\.52 GB/);
  assert.ok(app.button('Cancel', strip));
  assert.equal(app.page('library').querySelector('.error'), null, 'no "wait or cancel" message with nothing to press');
  cancelIsThereWhenNamed(app);

  // A window that starts while a job runs draws it straight away.
  const reloaded = await boot({ running: 'install', jobView: { kind: 'install', running: true, steps: [{ label: 'Getting the level', state: 'running', detail: '', fraction: null }] } });
  assert.ok(!reloaded.activity().classList.contains('hidden') && reloaded.button('Cancel', reloaded.activity()));
});

test('installing the helper and making a submission are jobs too: at once, with a bar that follows the download, and Cancel', async () => {
  const app = await boot({ holdJobs: true });
  await app.document.getElementById('tab-settings').click();
  await flush();
  const root = app.page('settings');
  app.button('Install helper', root).click();
  assert.ok(app.button('Working…', root.querySelector('#helper-panel')).disabled, 'at once');
  await flush();
  const panel = () => app.page('settings').querySelector('#helper-panel');
  assert.deepEqual(panel().querySelectorAll('li').map((node) => node.textContent), ['Getting the list of checksums', 'Downloading the helper', 'Checking that it runs']);
  await app.emit('job-progress', { kind: 'helper_install', step: 1, total: 3, label: '', state: 'done', detail: '', fraction: null });
  await app.emit('job-progress', { kind: 'helper_install', step: 2, total: 3, label: '', state: 'running', detail: '', fraction: null });
  await app.emit('job-progress', { kind: 'helper_install', step: 2, total: 3, label: '', state: 'note', detail: '17.0 of 34.0 MB: 50%', fraction: 0.5 });
  assert.equal(panel().querySelector('.bar').getAttribute('aria-valuenow'), '50');
  assert.equal(panel().querySelector('.bar').getAttribute('aria-busy'), 'false');
  await app.press('Cancel', panel());
  assert.equal(app.commands('cancel_job').length, 1);
  await app.fail({ code: 'cancelled', message: 'Cancelled.', hint: 'Nothing was installed.' }, 'helper_install');
  assert.match(panel().textContent, /Not installed/);
  assert.match(panel().textContent, /Cancelled/);
  assert.equal(app.button('Install helper', panel()).disabled, false);

  // The same in the song dialog, where closing the dialog calls the install off.
  await app.document.getElementById('tab-library').click();
  await flush();
  await app.openLevel('one');
  await app.press('Send to headset');
  await app.tap('Install', app.overlay());
  assert.ok(app.button('Working…', app.overlay()).disabled && app.overlay().querySelector('#helper-progress'));
  assert.ok(app.button('Cancel', app.overlay().querySelector('#helper-progress')));
  assert.ok(app.button('Choose file…', app.overlay()).disabled);
  await app.press('Cancel and close', app.overlay());
  assert.equal(app.commands('cancel_job').length, 2);
  assert.ok(!app.overlay().classList.contains('open'));

  // A submission: the button works at once, the stages are named, and it can be stopped.
  const submit = await boot({ holdJobs: true, picked: '/levels/mine.zip' });
  await submit.document.getElementById('tab-submit').click();
  await flush();
  await submit.press('Choose the built level', submit.page('submit'));
  const link = submit.page('submit').querySelector('#submit-source_url');
  link.value = LINK;
  await link.dispatch('input');
  submit.button('Check the level and make the submission file', submit.page('submit')).click();
  assert.ok(submit.button('Working…', submit.page('submit')).disabled);
  await flush();
  assert.ok(submit.page('submit').querySelector('#job-panel').textContent.includes('Packing the level and drawing its preview pictures'));
  assert.ok(submit.button('Cancel', submit.page('submit')));
  assert.equal(submit.jobs('submit').length, 1);
  cancelIsThereWhenNamed(submit);
});

// ---------------------------------------------------------------- the library when it cannot be reached

test('a library that cannot be reached says why, and offers Try again and a folder on this computer', async () => {
  const offline = { code: 'library_offline', message: 'The level library could not be reached: this computer has no connection to it.',
    hint: 'Check the internet connection and try again, or use a folder of levels on this computer.' };
  const app = await boot({ libraryFails: offline, picked: '/shared/levels' });
  let trouble = app.page('library').querySelector('#library-trouble');
  assert.match(trouble.textContent, /could not be reached: this computer has no connection/);
  assert.match(trouble.textContent, /Check the internet connection and try again/);
  assert.ok(app.button('Try again', trouble) && app.button('Use a folder on this computer…', trouble) && app.button('Make a level', trouble));
  assert.equal(app.button('Open Settings', app.page('library')), undefined, 'nothing sends the person off to hunt for a setting');
  // Each reason is the backend's own plain sentence, the code included for a server error.
  app.world.libraryFails = { code: 'library_server_error', message: 'The level library’s server answered with an error (HTTP 503).', hint: 'Try again in a little while, or use a folder of levels on this computer.' };
  await app.press('Try again', trouble);
  assert.match(app.page('library').querySelector('#library-trouble').textContent, /HTTP 503/);
  app.world.libraryFails = { code: 'library_not_there', message: 'The public level library is not available at its address yet.', hint: 'It may not have opened yet. Try again later, or use a folder of levels on this computer.' };
  await app.press('Try again', app.page('library'));
  assert.match(app.page('library').querySelector('#library-trouble').textContent, /not available at its address yet/);

  // "Use a folder on this computer" opens the folder picker and sets the library directly.
  app.world.libraryFails = null;
  await app.press('Use a folder on this computer…', app.page('library'));
  assert.equal(app.commands('dialog.open').length, 1);
  assert.equal(app.world.settings.index_source, '/shared/levels');
  assert.equal(app.page('library').querySelector('#library-trouble'), null);
  assert.equal(app.page('library').querySelectorAll('.card').length, 2);
  assert.deepEqual(current(app), ['library'], 'without a trip through Settings');
});

test('a saved copy of the library stays on screen with a note, and a failed reload does not take the levels away', async () => {
  const problem = { code: 'library_offline', message: 'The level library could not be reached: this computer has no connection to it.', hint: 'Check the internet connection and try again, or use a folder of levels on this computer.' };
  const app = await boot({ libraryHow: 'offline', libraryProblem: problem });
  const saved = app.page('library').querySelector('#library-saved');
  assert.match(saved.textContent, /Showing a saved copy of the library\..*no connection/);
  assert.ok(app.button('Try again', saved) && app.button('Use a folder on this computer…', saved));
  assert.equal(app.page('library').querySelectorAll('.card').length, 2, 'the saved levels are shown');
  // Reload: the button says so and cannot be pressed twice; when it fails, the levels stay.
  const held = gate();
  const real = app.world.libraryFails;
  app.world.libraryFails = null;
  app.world.libraryHow = 'fresh';
  await app.press('Try again', saved);
  assert.equal(app.page('library').querySelector('#library-saved'), null, 'back to the live library');
  app.world.libraryFails = { code: 'library_server_error', message: 'The level library’s server answered with an error (HTTP 500).', hint: 'Try again in a little while.' };
  await app.press('Reload', app.page('library'));
  assert.match(app.page('library').querySelector('#library-trouble').textContent, /HTTP 500/);
  assert.equal(app.page('library').querySelectorAll('.card').length, 2);
  assert.ok(real === undefined && held);
});

// ---------------------------------------------------------------- making a level

test('"Make a level" says what is needed, gives the repository and a starter prompt to copy, and leads to Submit', async () => {
  const app = await boot();
  await app.document.getElementById('tab-make').click();
  await flush();
  const root = app.page('make');
  assert.match(root.querySelector('#make-needs').textContent, /AI coding assistant.*Claude Code or Codex/);
  assert.match(root.querySelector('#make-needs').textContent, /Gunkata repository.*song.*link.*headset/);
  assert.equal(root.querySelector('#make-steps').querySelectorAll('li').length, 4);
  await app.press('Open the repository', root);
  assert.deepEqual(app.commands('open_url'), [{ url: 'https://github.com/owner/gunkata' }]);
  const box = root.querySelector('#make-prompt');
  assert.equal(box.value, 'Clone https://github.com/owner/gunkata and read CLAUDE.md. Make me a Gunkata level for this song: <path or link>. '
    + 'Theme: <describe the world>. Follow the workflow in the repository; my headset is connected.');
  const song = root.querySelector('#make-song');
  song.value = '~/Music/derezzed.mp3';
  await song.dispatch('input');
  const theme = root.querySelector('#make-theme');
  theme.value = 'a neon grid chase';
  await theme.dispatch('input');
  assert.match(box.value, /for this song: ~\/Music\/derezzed\.mp3\. Theme: a neon grid chase\. /);
  await app.press('Copy the prompt', root);
  assert.equal(app.world.clipboard, box.value);
  assert.match(root.querySelector('#make-copied').textContent, /Copied/);
  assert.match(root.querySelector('#make-next').textContent, /listens to the song, drafts.*builds.*checks.*sends it to your headset.*asks how it played/);
  await app.press('Submit it here', root);
  assert.deepEqual(current(app), ['submit']);
  // Submit, the first run and the empty states all lead here.
  await app.press('How to make a level', app.page('submit'));
  assert.deepEqual(current(app), ['make']);
  await app.document.getElementById('tab-setup').click();
  await flush();
  assert.ok(app.button('Make a level', app.page('setup')));
  await app.document.getElementById('tab-installed').click();
  await flush();
  assert.ok(app.button('Make a level', app.page('installed')), 'no levels on the headset yet');
  const empty = await boot({ libraryFails: { code: 'no_library', message: 'There is no public level library yet.', hint: '' } });
  assert.ok(empty.button('Make a level', empty.page('library')) && empty.button('Use a folder on this computer…', empty.page('library')));
  assert.equal(empty.button('Try again', empty.page('library')), undefined, 'there is no address to try');
});

test('a page opened from a button on another page has "Back to" that page, which comes back as it was', async () => {
  const app = await boot({ picked: '/levels/Mine - Stage.zip' });
  const bar = app.document.getElementById('page-back');
  assert.ok(bar.classList.contains('hidden'), 'the library, reached by itself, has no way back to offer');
  await app.document.getElementById('tab-make').click();
  await flush();
  assert.ok(bar.classList.contains('hidden'), 'a tab leaves no way back to offer: the tabs are the way round');
  const song = app.page('make').querySelector('#make-song');
  song.value = '~/Music/mine.mp3';
  await song.dispatch('input');

  // Make a level -> Submit it here: the Submit page says where it came from, and the focus is on the way back.
  await app.press('Submit it here', app.page('make'));
  assert.deepEqual(current(app), ['submit']);
  assert.ok(!bar.classList.contains('hidden'));
  const back = app.document.getElementById('back-button');
  assert.equal(back.textContent, '← Back to Make a level');
  assert.equal(back.getAttribute('aria-label'), 'Back to Make a level');
  assert.equal(back.tagName, 'BUTTON', 'a real button: Tab reaches it, Enter and Space press it');
  assert.equal(app.document.activeElement, back);
  await app.press('Choose the built level', app.page('submit'));
  const mapper = app.page('submit').querySelector('#submit-mapper');
  mapper.value = 'Mike';
  await mapper.dispatch('input');

  // Back: the Make page with its instructions, its starter prompt and what was typed in it.
  await app.press('← Back to Make a level');
  assert.deepEqual(current(app), ['make']);
  assert.ok(bar.classList.contains('hidden'), 'back is not a new step forward: no "Back to Submit" loop');
  assert.equal(app.page('make').querySelector('#make-song').value, '~/Music/mine.mp3');
  assert.match(app.page('make').querySelector('#make-prompt').value, /for this song: ~\/Music\/mine\.mp3\./);
  assert.equal(app.page('make').querySelector('#make-steps').querySelectorAll('li').length, 4);
  assert.equal(app.document.activeElement, app.page('make').querySelector('h2'), 'the focus lands on the page heading');

  // The chosen level and what was typed on the Submit page are still there when it is opened again.
  await app.press('Submit it here', app.page('make'));
  assert.match(app.page('submit').querySelector('#submit-level').textContent, /Mine - Stage/);
  assert.equal(app.page('submit').querySelector('#submit-mapper').value, 'Mike');
  // And the other way: Submit -> How to make a level -> back to Submit.
  await app.press('How to make a level', app.page('submit'));
  assert.equal(app.document.getElementById('back-button').textContent, '← Back to Submit a level');
  await app.press('← Back to Submit a level');
  assert.deepEqual(current(app), ['submit']);
  await app.document.getElementById('tab-library').click();
  await flush();
  assert.ok(bar.classList.contains('hidden'), 'a tab clears the way back');

  // A level page -> Open the Device page -> back to the same level page.
  const away = await boot({ noHeadset: true });
  await away.openLevel('two');
  await away.press('Open the Device page', away.page('library'));
  assert.deepEqual(current(away), ['device']);
  await away.press('← Back to Library');
  assert.deepEqual(current(away), ['library']);
  assert.match(away.page('library').querySelector('h2').textContent, /Song two - Arena/, 'the level that was open, not the list');
});

// ---------------------------------------------------------------- levels on the headset: one name, older copies tidied

test('the Installed page marks older copies of a level and removes them in one go', async () => {
  const copy = (name, older, location) => ({ name, location: location || 'mix', title: 'For The Emperor - Scrap Basilica', artist: '', mapper: 'Gunkata', requires: [],
    stem: 'for-the-emperor-scrap-basilica', older });
  const app = await boot({ installed: [copy('For The Emperor - Scrap Basilica', true), copy('Gunkata-for-the-emperor-scrap-basilica', false), copy('WhipFit-for-the-emperor-scrap-basilica-v14', true),
    { name: 'Gunkata-derezzed-grid-pursuit', location: 'mix', title: 'Derezzed - Grid Pursuit', artist: '', mapper: '', requires: [], stem: 'derezzed-grid-pursuit', older: false }] });
  await app.document.getElementById('tab-installed').click();
  await flush();
  const root = app.page('installed');
  assert.equal(root.querySelectorAll('tr').length, 5);
  assert.equal(root.querySelectorAll('button').filter((node) => node.textContent === 'Remove older versions of this level').length, 1, 'offered once, on the newest copy');
  assert.match(root.textContent, /2 older copies are on the headset too/);
  assert.equal(root.querySelectorAll('.status').filter((node) => node.textContent === 'Older copy').length, 2);
  await app.press('Remove older versions of this level', root);
  assert.deepEqual(app.commands('remove_older'), [{ serial: 'Q1', stem: 'for-the-emperor-scrap-basilica' }]);
  assert.equal(app.page('installed').querySelectorAll('tr').length, 3);
  assert.equal(app.button('Remove older versions of this level', app.page('installed')), undefined);
  // Removing one level: the button says so and nothing else can be removed until the headset has answered.
  await app.press('Remove', app.page('installed'));
  assert.equal(app.commands('remove_installed').length, 1);
});

// ---------------------------------------------------------------- a game patched elsewhere

test('a game that already has Gunkata but no original on this computer is set up, and the way back to the original is explained', async () => {
  const elsewhere = Object.assign({}, PATCHED, { backup_present: false, original_elsewhere: true, file: Object.assign({}, PATCHED.file, { label: 'Mod kit with complete enemy sets and effects' }) });
  const app = await boot({ modkit: elsewhere });
  // Sending works as on any set-up game.
  await app.openLevel('one');
  assert.equal(app.page('library').querySelector('#kit-notice'), null);
  await app.document.getElementById('tab-settings').click();
  await flush();
  const panel = app.page('settings').querySelector('#game-panel');
  assert.match(panel.textContent, /Gunkata is set up/);
  const note = panel.querySelector('#original-note').textContent;
  assert.match(note, /Everything works: levels can be sent to this headset as it is/);
  assert.match(note, /“Restore original game” is not available on this computer, because the original game file was not backed up here/);
  assert.match(note, /on the computer that set Gunkata up/);
  assert.match(note, /install it again from the store/);
  assert.ok(app.button('Restore original game', panel).disabled);
  // Setup shows the step as done, and does not offer a patch that could only fail.
  await app.document.getElementById('tab-setup').click();
  await flush();
  const setup = app.page('setup');
  assert.ok(setup.querySelector('#step-patch').classList.contains('done'));
  assert.ok(app.button('Patch again', setup).disabled);
  assert.match(setup.textContent, /There is nothing to do here: Gunkata is on your game/);
  assert.ok(app.button('Open the library', setup));
});

// ---------------------------------------------------------------- enemy packs

const QUESTION = 'This level adds new enemies to your game. Gunkata rebuilds your game file and copies it to the headset (about 1.5 GB). This usually takes one to two minutes.';
const SENTINELS = { id: 'test.sentinels', version: '1.0.0', sha256: 'c'.repeat(64), name: 'Sentinels', author: 'Someone', license: 'MIT', description: 'Three box-built tiers.',
  builtin: false, enemy_sets: ['Sentinels'], prop_materials: [], path: 'packed/packs/test.sentinels', preview: 'packed/pack-test.sentinels.png', bytes: 61234, triangles: 1234 };
const MARINES = { id: 'gunkata.marines', version: '1.0.0', sha256: 'd'.repeat(64), name: 'Marines', author: 'Gunkata', builtin: true, enemy_sets: ['Marines'], prop_materials: [] };
const packed = () => level('packed', { requires: ['obstacleSet:Hidden', 'enemySet:Marines', 'enemySet:Sentinels'], packs: [MARINES, SENTINELS] });

test('a level with enemies of its own shows them, asks its one question at the first send, and then goes on by itself', async () => {
  const app = await boot({ levels: [level('one'), packed()], remembered: { packed: '/music/packed.mp3' } });
  await app.document.getElementById('tab-library').click();
  await flush();
  await app.openLevel('packed');
  const root = app.page('library');
  // Its enemies, with their picture and who made them. They are no reason to set up or update: the game has Gunkata.
  assert.match(root.querySelector('#level-packs').textContent, /Sentinels by Someone/);
  assert.match(root.querySelector('#level-packs').textContent, /Three box-built tiers/);
  assert.doesNotMatch(root.querySelector('#level-packs').textContent, /Marines|triangles/);
  assert.ok(app.commands('library_image').some((call) => call.path === 'packed/pack-test.sentinels.png'));
  assert.match(root.querySelector('#packs-note').textContent, /adds them to your game the first time you send the level.*copies it to the headset \(about 1\.5 GB\)\. This usually takes one to two minutes\..*nothing in a pack is run/);
  assert.equal(root.querySelector('#kit-notice'), null);
  // The send is as any other. The backend finds the game lacks them: the one question, in its exact words, and two answers.
  await app.press('Send to headset', root);
  assert.equal(app.jobs('install').length, 1);
  assert.equal(app.jobs('install')[0].request.allow_rebuild, false);
  await app.fail({ code: 'needs_pack_rebuild', message: QUESTION, hint: 'New: Sentinels by Someone. Your original game file stays backed up on this computer. Nothing was changed yet.' });
  assert.match(root.textContent, new RegExp(QUESTION.replace(/[.()]/g, '\\$&')));
  assert.equal(View.REBUILD_QUESTION, QUESTION);
  assert.ok(app.button('Not now', root));
  // Yes: one more send, allowed to rebuild, with the extra stage in its list. Nothing else is asked.
  await app.press('Rebuild my game file and send the level', root);
  assert.equal(app.jobs('install').length, 2);
  assert.equal(app.jobs('install')[1].request.allow_rebuild, true);
  assert.deepEqual(root.querySelector('#send-stages').querySelectorAll('li').map((node) => node.textContent).slice(1, 3), ['Checking the headset', 'Adding the level\'s enemies to your game']);
  const before = app.commands('modkit_status').length;
  await app.finish();
  assert.match(root.textContent, /Installed\./);
  assert.ok(app.commands('modkit_status').length > before, 'the game file changed: what the app knows of it is read again');
  // A clash with a level on the headset is said as it is, with nothing to press but what the message names.
  await app.press('Send to headset', root);
  await app.fail({ code: 'pack_conflict', message: '"Song packed - Arena" and "Rival", which is on the headset, cannot be in the game together: they bring enemies called "Sentinels" from two different packs (a and b).', hint: 'Remove "Rival" on the Installed page first.' });
  assert.match(root.textContent, /cannot be in the game together.*Remove "Rival" on the Installed page first/);
  assert.equal(app.button('Rebuild my game file', root), undefined);
});

test('with packs switched off remotely, a level that brings enemies is "not available right now" and the rest is as ever', async () => {
  const app = await boot({ levels: [level('one'), packed()], packsEnabled: false });
  await app.document.getElementById('tab-library').click();
  await flush();
  await app.openLevel('packed');
  const root = app.page('library');
  assert.match(root.querySelector('#packs-off').textContent, /This level is not available right now\./);
  assert.ok(app.button('Send to headset', root).disabled && app.button('Use my own file', root).disabled);
  assert.equal(root.querySelector('#packs-note'), null);
  await app.press('← All levels');
  await app.openLevel('one');
  assert.ok(!app.button('Send to headset', app.page('library')).disabled);
  assert.equal(app.page('library').querySelector('#packs-off'), null);
  await app.document.getElementById('tab-settings').click();
  await flush();
  assert.match(app.page('settings').querySelector('#packs-switched-off').textContent, /switched off for the moment/);
});

test('removing a level keeps its enemies unless asked; Settings lists the packs and takes an unused one out with a rebuild', async () => {
  const installedLevel = { name: 'Gunkata-packed', location: 'mix', title: 'Song packed - Arena', artist: '', mapper: '', requires: [], stem: 'packed', older: false };
  const listed = [Object.assign({ stored: false, stored_bytes: 0, in_game: true, used_by: [] }, MARINES),
    Object.assign({ stored: true, stored_bytes: 61234, in_game: true, used_by: ['Song packed - Arena'] }, SENTINELS)];
  const app = await boot({ installed: [installedLevel], orphans: [SENTINELS], packList: listed });
  // Settings, "Enemy packs": name, author, size, the level that uses it; a pack in use cannot be removed, the kit's own never.
  await app.document.getElementById('tab-settings').click();
  await flush();
  let panel = app.page('settings').querySelector('#packs-panel');
  const rows = panel.querySelectorAll('.pack-row');
  assert.equal(rows.length, 2);
  assert.match(rows[0].textContent, /Marines by Gunkata.*Part of Gunkata/);
  assert.equal(rows[0].querySelectorAll('button').length, 0);
  assert.match(rows[1].textContent, /Sentinels by Someone.*in your game · 60 KB on this computer.*Used by Song packed - Arena/);
  assert.ok(app.button('Remove', rows[1]).disabled);

  // The level is removed: its enemies are named, and keeping them is the first answer. Nothing is rebuilt.
  await app.document.getElementById('tab-installed').click();
  await flush();
  await app.press('Remove', app.page('installed'));
  let left = app.page('installed').querySelector('#orphan-packs');
  assert.match(left.textContent, /Its enemies are still in your game: Sentinels by Someone\..*Keeping them costs nothing.*rebuilds your game file and copies it to the headset \(about 1\.5 GB\)\. This usually takes one to two minutes\./);
  assert.deepEqual(left.querySelectorAll('button').map((node) => [node.textContent, node.className]), [['Keep them', 'action'], ['Take them out of my game', 'plain']]);
  await app.press('Keep them', left);
  assert.equal(app.page('installed').querySelector('#orphan-packs'), null);
  assert.equal(app.jobs('packs_sync').length, 0);

  // Asked to, the app rebuilds the game file without them: a job with its steps and Cancel, like patching.
  app.world.installed = [installedLevel];
  await app.document.getElementById('tab-installed').click();
  await flush();
  await app.press('Remove', app.page('installed'));
  await app.press('Take them out of my game', app.page('installed'));
  assert.equal(app.jobs('packs_sync').length, 1);
  assert.ok(app.button('Cancel', app.page('installed')));
  app.world.synced = true;
  await app.emit('job-finished', { kind: 'packs_sync', ok: true, result: { message: 'Your game file was rebuilt. Start Pistol Whip on the headset.' }, error: null });

  // In Settings, a pack no level uses can be removed; while the game still holds it that means a rebuild first, and it is asked.
  app.world.synced = false;
  app.world.packList = [listed[0], Object.assign({}, listed[1], { used_by: [] })];
  await app.document.getElementById('tab-settings').click();
  await flush();
  panel = app.page('settings').querySelector('#packs-panel');
  assert.match(panel.textContent, /No level on the headset uses it/);
  await app.press('Remove', panel.querySelectorAll('.pack-row')[1]);
  assert.equal(app.jobs('packs_sync').length, 2);
  assert.equal(app.commands('remove_pack').length, 0, 'not before the game file is rebuilt');
  app.world.synced = true;
  await app.emit('job-finished', { kind: 'packs_sync', ok: true, result: { message: 'Your game file was rebuilt.' }, error: null });
  assert.deepEqual(app.commands('remove_pack'), [{ serial: 'Q1', sha256: SENTINELS.sha256 }]);
  assert.equal(app.page('settings').querySelector('#packs-panel').querySelectorAll('.pack-row').length, 1);
});

test('the Submit page packs a level\'s own enemies without asking about the kit, and says when the pack is not beside the ZIP', async () => {
  const described = { title: 'Mine - Stage', song_title: 'Mine', artist: 'Me', mapper: 'Me', description: 'Mine.', seconds: 100, requires: ['obstacleSet:Hidden', 'enemySet:Sentinels'],
    packs: [MARINES, SENTINELS], packs_dir: '/levels/mine.packs', packs_found: true, needs_kit_change: false };
  const app = await boot({ picked: '/levels/mine.zip', described });
  await app.document.getElementById('tab-submit').click();
  await flush();
  const root = app.page('submit');
  await app.press('Choose the built level', root);
  assert.match(root.querySelector('#submit-level').textContent, /uses hidden obstacles, Sentinels enemies/);
  assert.match(root.querySelector('#submit-packs').textContent, /brings its own enemies: Sentinels by Someone\. They are packed and checked with the level/);
  assert.equal(root.querySelector('#submit-kit_pull_request'), null);
  assert.equal(root.querySelector('#submit-packs-missing'), null);
  app.world.described = Object.assign({}, described, { packs_found: false });
  await app.press('Choose another level', root);
  assert.match(root.querySelector('#submit-packs-missing').textContent, /not beside the ZIP.*\/levels\/mine\.packs/);
});

test('the Maintainer page lists a submission\'s enemy pack with its picture and figures before it is sent', async () => {
  const entry = packed();
  const app = await maintainerPage({ queue: [submission(14, { fetched: fetchedItem(14, entry), facts: Object.assign(submission(14).facts, { brings_pack: true }) })],
    remembered: { packed: '/music/packed.mp3' }, settings: Object.assign({}, MAINTAINER, { song_choice: '' }) });
  const root = app.page('maintainer');
  await app.press('Open', root);
  assert.match(root.querySelector('.pack-stats').textContent, /Sentinels by Someone · enemy set Sentinels · 1,234 triangles · 60 KB · test\.sentinels 1\.0\.0 · MIT/);
  assert.ok(app.commands('library_image').some((call) => call.review && call.path === '14-packed/packed/pack-test.sentinels.png'));
  await app.press('Install as test level', root);
  await app.fail({ code: 'needs_pack_rebuild', message: QUESTION, hint: '' });
  await app.press('Rebuild my game file and send the level', root);
  const request = app.jobs('install')[1].request;
  assert.deepEqual([request.review, request.allow_rebuild], ['/data/review/14-packed', true]);
});

test('patching when a level\'s enemy pack cannot be found stops and asks: rebuild without it, or cancel; the Installed page then marks the level', async () => {
  const level = { name: 'Gunkata-packed', location: 'mix', title: 'Song packed - Arena', artist: '', mapper: '', requires: [], stem: 'packed', older: false, needs_pack: false };
  const app = await boot({ modkit: PATCHED, installed: [level] });
  await app.document.getElementById('tab-setup').click();
  await flush();
  const root = app.page('setup');
  await app.press('Patch again', root);
  assert.equal(app.commands('start_job').at(-1).request, null, 'an ordinary patch asks for nothing special');
  await app.emit('job-finished', { kind: 'patch', ok: false, result: null, error: { code: 'packs_unavailable',
    message: '"Song packed - Arena" on your headset needs the enemy pack "Sentinels", which is no longer on this computer and could not be fetched again.',
    hint: 'Nothing was changed. You can rebuild without it: that level will then not work until you send it again, and the app offers to remove it from the headset. Or cancel, and try again when the level library can be reached.' } });
  const choice = root.querySelector('#packs-unavailable');
  assert.match(root.textContent, /"Song packed - Arena" on your headset needs the enemy pack "Sentinels".*Nothing was changed/);
  assert.deepEqual(choice.querySelectorAll('button').map((node) => node.textContent), ['Rebuild without it', 'Cancel']);
  // Cancel: the message goes, nothing was started.
  await app.press('Cancel', choice);
  assert.equal(root.querySelector('#packs-unavailable'), null);
  assert.equal(app.jobs('patch').length, 1);
  // Rebuild without it: the patch runs again, saying so.
  await app.press('Patch again', root);
  await app.emit('job-finished', { kind: 'patch', ok: false, result: null, error: { code: 'packs_unavailable', message: 'It needs a pack.', hint: 'Nothing was changed.' } });
  await app.press('Rebuild without it', root.querySelector('#packs-unavailable'));
  assert.deepEqual(app.commands('start_job').at(-1).request, { without_missing_packs: true });
  app.world.installed = [Object.assign({}, level, { needs_pack: true })];
  await patched(app, { result: { message: 'Your game is patched, without the enemies of "Song packed - Arena".', needs_pack: ['Song packed - Arena'] } });
  assert.match(root.textContent, /without the enemies of "Song packed - Arena"/);
  await app.press('Open the Installed page', root.querySelector('#needs-pack-after'));
  await flush();
  const installed = app.page('installed');
  assert.match(installed.querySelector('#needs-pack').textContent, /This level needs its enemy pack: “Song packed - Arena”\..*does not work until you send it again from the library/);
  assert.match(installed.querySelector('.needs-pack').textContent, /Needs its enemy pack/);
  // The app offers to remove it from the headset.
  await app.press('Remove it from the headset', installed.querySelector('#needs-pack'));
  await flush();
  assert.deepEqual(app.commands('remove_installed').map((call) => call.name), ['Gunkata-packed']);
  assert.equal(app.page('installed').querySelector('#needs-pack'), null);
});


// ---------------------------------------------------------------- Steam on this PC (the Windows app)

const STEAM_SETTINGS = { serial: '', setup_done: false, song_choice: '', maintainer: false, review_dir: '', index_source: '', adb_path: '', max_offset_seconds: 5, target: '' };

test('on Windows with only Steam found, Setup is three steps and one button; a running game is never closed; afterwards the mod.io screen is explained', async () => {
  const app = await boot({ steamSupported: true, noHeadset: true, steam: STEAM_NOT_SET_UP, settings: Object.assign({}, STEAM_SETTINGS) });
  assert.deepEqual(current(app), ['setup']);
  const root = app.page('setup');
  assert.equal(root.querySelector('#target-choice'), null, 'only one place to play was found: no question');
  assert.match(root.querySelector('#target-line').textContent, /Where you play: Steam on this PC/);
  assert.deepEqual(root.querySelectorAll('li').filter((node) => /^step-/.test(node.id || '')).map((node) => node.querySelector('strong').textContent), ['Find Pistol Whip in Steam', 'Check the game', 'Set up Gunkata on your game']);
  assert.ok(root.querySelector('#step-steam-patch').classList.contains('running'));
  assert.doesNotMatch(root.textContent, /SteamLibrary|adb|USB/, 'no paths and no headset words until the details are opened');
  assert.match(root.textContent, /nothing is uploaded/i);
  assert.match(app.document.getElementById('headset-chip').textContent, /Steam · Pistol Whip 1\.6\.0\.3/);

  // The game is running: one plain line and the one button; nothing starts until it is closed.
  app.world.steam = Object.assign({}, STEAM_NOT_SET_UP, { running: true });
  await app.press('Look again', root);
  assert.match(root.querySelector('#steam-running').textContent, /Pistol Whip is running.*never closes the game itself/);
  assert.equal(app.button('Set up Gunkata', root), undefined);
  await app.press('Close Pistol Whip and try again', root);
  assert.equal(app.jobs('patch').length, 0, 'still running: nothing was started');
  app.world.steam = STEAM_NOT_SET_UP;
  await app.press('Close Pistol Whip and try again', root);
  assert.deepEqual(app.jobs('patch').map((call) => [call.serial, call.target]), [['', 'steam']]);
  assert.deepEqual(root.querySelector('#job-panel').querySelectorAll('li').map((node) => node.querySelector('div').textContent), ['Check your game', 'Set Gunkata up in your game\'s files', 'Check the game\'s files']);
  assert.ok(app.button('Cancel', root), 'Cancel is beside the steps');
  app.world.steam = STEAM_SET_UP;
  await app.emit('job-finished', { kind: 'patch', ok: true, result: { message: 'Gunkata is set up on your game.', file: {}, needs_pack: [] }, error: null });
  assert.match(root.querySelector('#modio-note').textContent, /mod\.io.*I AGREE/);
  await app.press('Start Pistol Whip', root);
  assert.equal(app.commands('steam_launch').length, 1, 'the game is started only when asked');
  assert.ok(root.querySelector('#step-steam-patch').classList.contains('done'));

  // Details, when asked for: the folders.
  await app.press('Details', root);
  assert.match(root.querySelector('#steam-details').textContent, /SteamLibrary.*Public/);
});

test('with a headset and Steam both there, two cards ask where you play; the choice is remembered and can be changed', async () => {
  const app = await boot({ steamSupported: true, steam: STEAM_SET_UP, settings: Object.assign({}, STEAM_SETTINGS) });
  const root = app.page('setup');
  assert.ok(root.querySelector('#target-choice'));
  assert.deepEqual(root.querySelectorAll('.target-card').map((node) => node.querySelector('strong').textContent), ['Quest headset', 'Steam on this PC']);
  assert.match(root.querySelector('#target-quest').textContent, /Connected: Quest 3/);
  await root.querySelector('#target-steam').click();
  await flush();
  assert.equal(app.world.settings.target, 'steam');
  assert.equal(root.querySelector('#target-choice'), null);
  await app.press('Change', root);
  // "Change" is not a dead end: keeping the choice puts the line back and changes nothing.
  await app.press('Keep Steam on this PC', root);
  assert.equal(root.querySelector('#target-choice'), null);
  assert.equal(app.world.settings.target, 'steam');
  await app.press('Change', root);
  await root.querySelector('#target-quest').click();
  await flush();
  assert.equal(app.world.settings.target, 'quest');
  assert.match(root.textContent, /Turn on developer mode/, 'the Quest guide');
});

test('a level is installed in Pistol Whip on Steam: the request names Steam, the first one explains mod.io, then "Start Pistol Whip"', async () => {
  const app = await boot({ steamSupported: true, noHeadset: true, steam: STEAM_SET_UP, remembered: { one: '/music/one.mp3' },
    settings: Object.assign({}, STEAM_SETTINGS, { setup_done: true, target: 'steam' }) });
  await app.openLevel('one');
  const root = app.page('library');
  assert.equal(app.button('Send to headset', root), undefined);
  assert.match(root.textContent, /To Pistol Whip on Steam, on this PC/);
  assert.match(root.textContent, /reads them from your own Steam copy of Pistol Whip on this PC/);
  await app.press('Install in Pistol Whip', root);
  const [job] = app.jobs('install');
  assert.deepEqual([job.serial, job.target, job.request.target, job.request.serial], ['', 'steam', 'steam', '']);
  assert.match(app.page('library').querySelector('#send-stages').textContent, /Adding it to Pistol Whip/);
  await app.finish({ result: { message: 'Installed. Start Pistol Whip from Steam. The level is under Remixes > Local.', audio: {}, target: 'steam', note: MODIO } });
  assert.match(root.querySelector('#modio-note').textContent, /I AGREE/);
  assert.ok(app.button('Start Pistol Whip', root));

  // Not set up (or Steam put the files back): the send leads to Setup first, as on a Quest.
  app.world.steam = Object.assign({}, STEAM_NOT_SET_UP, { state: 'restored_by_steam', title: 'Steam restored your game files', message: 'Steam restored your game files, so Gunkata is no longer on your game.' });
  await app.document.getElementById('tab-setup').click();
  await flush();
  assert.match(app.page('setup').querySelector('#steam-state').textContent, /Steam restored your game files/);
  assert.ok(app.button('Set up Gunkata', app.page('setup')));
});

test('a game Gunkata cannot use on Steam says the one sentence and what to do, and nothing can be installed', async () => {
  const refused = Object.assign({}, STEAM_NOT_SET_UP, { state: 'wrong_version', title: 'Another game version', can_setup: false,
    message: 'Gunkata supports Pistol Whip 1.6.0.3 on Steam; yours is a different version (Steam build 1000).', hint: 'Update the game in Steam, then press "Check again". Nothing was changed.' });
  const app = await boot({ steamSupported: true, noHeadset: true, steam: refused, settings: Object.assign({}, STEAM_SETTINGS, { setup_done: true, target: 'steam' }) });
  await app.openLevel('one');
  const root = app.page('library');
  assert.match(root.querySelector('#steam-block').textContent, /supports Pistol Whip 1\.6\.0\.3 on Steam; yours is.*Update the game in Steam/);
  assert.ok(app.button('Install in Pistol Whip', root).disabled);
  await app.document.getElementById('tab-setup').click();
  await flush();
  assert.match(app.page('setup').querySelector('#step-steam-check').textContent, /Update the game in Steam/);
  assert.equal(app.button('Set up Gunkata', app.page('setup')), undefined);
});

test('an older Gunkata on the game offers the update in one line, on Steam and on a Quest', async () => {
  const steam = await boot({ steamSupported: true, noHeadset: true, settings: Object.assign({}, STEAM_SETTINGS, { target: 'steam' }),
    steam: Object.assign({}, STEAM_SET_UP, { state: 'update_available', title: 'Update available', kit_version: '0.8.0', message: 'Update available: Boltgun and Magnum are now in the gun case.' }) });
  const root = steam.page('setup');
  assert.match(root.querySelector('#step-steam-patch').textContent, /Update available: Boltgun and Magnum are now in the gun case\./);
  await steam.press('Update Gunkata', root);
  assert.equal(steam.jobs('patch')[0].target, 'steam');

  const quest = await boot({ modkit: Object.assign({}, PATCHED, { update_available: true, update_note: 'Boltgun and Magnum are now in the gun case.' }) });
  assert.match(quest.page('library').querySelector('#kit-update-offer').textContent, /Update available: Boltgun and Magnum are now in the gun case\./);
  await quest.press('Update Gunkata on your game', quest.page('library'));
  assert.deepEqual(current(quest), ['setup']);
  assert.deepEqual(quest.jobs('patch').map((call) => [call.serial, call.target]), [['Q1', null]]);
  assert.match(quest.page('setup').querySelector('#kit-update').textContent, /Boltgun and Magnum/);
});

test('the Installed page and Settings work on the Steam game: its levels folder, removal, and the two ways back to the original files', async () => {
  const app = await boot({ steamSupported: true, noHeadset: true, steam: STEAM_SET_UP, settings: Object.assign({}, STEAM_SETTINGS, { setup_done: true, target: 'steam' }),
    installed: [{ name: 'Gunkata-one', location: 'mix', title: 'Song one - Arena', artist: '', mapper: '', requires: [], stem: 'one', older: false, needs_pack: false }] });
  await app.document.getElementById('tab-installed').click();
  await flush();
  const installed = app.page('installed');
  assert.match(installed.textContent, /levels folder on this PC/);
  assert.deepEqual(app.commands('installed').pop(), { serial: '', target: 'steam' });
  await app.press('Remove', installed);
  assert.deepEqual(app.commands('remove_installed').pop(), { name: 'Gunkata-one', location: 'mix', serial: '', target: 'steam' });

  await app.document.getElementById('tab-settings').click();
  await flush();
  const panel = app.page('settings').querySelector('#game-panel');
  assert.match(panel.textContent, /Verify integrity of game files/);
  assert.match(app.page('settings').textContent, /changes three files in Pistol Whip’s Steam folder/);
  assert.deepEqual(app.commands('enemy_packs').pop(), { serial: '', target: 'steam' });
  await app.press('Restore original game', panel);
  assert.deepEqual(app.jobs('restore').map((call) => call.target), ['steam']);
});


test('Gunkata copied in by hand (no backup): nothing offers to patch; Steam is asked to put the originals back', async () => {
  const handCopied = Object.assign({}, STEAM_SET_UP, { state: 'update_available', title: 'Update available', kit_version: '0.8.0', can_setup: false, can_restore: false,
    needs_steam_verify: true, message: 'Update available: Boltgun and Magnum are now in the gun case. Your game has Gunkata 0.8.0 copied in by hand, without the backup of your original files that this app makes.',
    hint: 'To update or undo it, Steam first puts the original files back: press "Let Steam verify the game files".' });
  const app = await boot({ steamSupported: true, noHeadset: true, steam: handCopied, settings: Object.assign({}, STEAM_SETTINGS, { setup_done: true, target: 'steam' }) });
  await app.document.getElementById('tab-setup').click();
  await flush();
  const root = app.page('setup');
  assert.ok(app.button('Update Gunkata', root).disabled, 'the update cannot run without the originals');
  await app.press('Let Steam verify the game files', root);
  assert.equal(app.commands('steam_validate').length, 1);
  assert.match(root.querySelector('#steam-verify').textContent, /When it has finished, press “Check again”/);
  await app.document.getElementById('tab-settings').click();
  await flush();
  assert.ok(app.button('Restore original game', app.page('settings')).disabled);
  assert.ok(app.button('Let Steam verify the game files', app.page('settings')));
});

test('Settings: "Draw see-through materials solid" is off, says what it is for, and a saved change reads the game again', async () => {
  const app = await boot();
  await app.document.getElementById('tab-settings').click();
  await flush();
  let root = app.page('settings');
  const solid = root.querySelector('#setting-opaque-see-through');
  assert.equal(solid.checked, false, 'off unless chosen');
  assert.match(root.textContent, /Draw see-through materials solid/);
  assert.equal(root.querySelector('#setting-opaque-see-through-help').textContent,
    'Turn this on if glass or glows in a level look wrong or invisible in your game. Gunkata then sets your game up again.');
  // Saving without changing it reads nothing again.
  await app.press('Save', root);
  const before = app.commands('modkit_status').length;
  assert.doesNotMatch(root.textContent, /for the change to see-through materials/);
  root.querySelector('#setting-opaque-see-through').checked = true;
  await root.querySelector('#setting-opaque-see-through').dispatch('change');
  await app.press('Save', root);
  await flush();
  assert.equal(app.world.settings.opaque_see_through, true);
  assert.ok(app.commands('modkit_status').length > before, 'the game is read again: its status now asks for setup');
  root = app.page('settings');
  assert.match(root.textContent, /Set Gunkata up on your game again for the change to see-through materials to take effect/);
});

// ---------------------------------------------------------------- updates of levels, and the library's news

const copyOf = (slug, version) => ({ name: 'Gunkata-' + slug, location: 'mix', title: 'Song ' + slug + ' - Arena', stem: slug, older: false, needs_pack: false, requires: [], version });

test('a level with a newer version in the library says so on its card, at the top and on its page, and "Update" replaces it', async () => {
  const app = await boot({ levels: [level('one', { version: '1.2.0', release_notes: 'A new ending.\nTry the last minute again.' }), level('two', { version: '1.0.0' }), level('three', { version: '2.0.0' })],
    installed: [copyOf('one', '1.0.0'), copyOf('two', '1.0.0'), copyOf('three', '')] });
  const root = app.page('library');
  const badge = (slug) => root.querySelectorAll('.card').find((node) => node.dataset.slug === slug).querySelector('.badge');
  assert.equal(badge('one').textContent, 'Update available');
  assert.equal(badge('two').textContent, 'Installed');
  assert.equal(badge('three').textContent, 'Installed', 'a copy whose version is not known is never called out of date');
  assert.match(root.querySelector('#library-update-count').textContent, /1 of your levels has a newer version\./);
  await app.press('Show it', root);
  assert.deepEqual(root.querySelectorAll('.card').map((node) => node.dataset.slug), ['one']);
  assert.match(root.querySelector('#library-only').textContent, /Showing the levels that have a newer version/);
  await app.press('Show all levels', root);
  assert.equal(root.querySelectorAll('.card').length, 3);

  await app.openLevel('one');
  assert.match(root.querySelector('#level-installed').textContent, /Update available Version 1\.2\.0 is in the library; version 1\.0\.0 is on your headset\./);
  assert.match(root.querySelector('#level-update').textContent, /You have version 1\.0\.0/);
  assert.equal(root.querySelector('#level-update').querySelector('#release-notes').textContent, 'A new ending.\nTry the last minute again.');
  assert.equal(app.button('Send to headset', root), undefined);
  app.world.helper = { found: true, managed: true, installable: true };
  app.world.installed = [copyOf('one', '1.0.0')];
  await app.press('Update', root);
  assert.equal(app.jobs('install')[0].request.replace_existing, true, 'the new version goes over the old copy');
  app.world.installed = [copyOf('one', '1.2.0')];
  await app.finish();
  assert.match(root.querySelector('#level-installed').textContent, /Installed Version 1\.2\.0 is on your headset\./);
  assert.ok(app.button('Send to headset', root));
  assert.equal(root.querySelector('#level-update'), null);
  assert.match(root.querySelector('#release-notes').textContent, /A new ending/, 'the notes stay on the page under their own heading');
  assert.match(root.textContent, /What changed in version 1\.2\.0/);
});

test('a library with nothing installed, or levels without versions, looks as before', async () => {
  const app = await boot({ installed: [] });
  const root = app.page('library');
  assert.equal(root.querySelectorAll('.badge').length, 0);
  assert.equal(root.querySelector('#library-update-count'), null);
  await app.openLevel('one');
  assert.equal(root.querySelector('#level-installed'), null);
  assert.equal(root.querySelector('#release-notes'), null);
  assert.ok(app.button('Send to headset', root));
});

test('the news from the remote config is shown once, and can open the library on the levels it is about', async () => {
  const notes = { id: '2026-12-levels-2', title: 'Two levels got better', body: 'Both have new endings.', levels: ['two'] };
  const app = await boot({ notes });
  const panel = () => app.document.getElementById('library-notes');
  assert.match(panel().textContent, /Two levels got better/);
  assert.match(panel().textContent, /Both have new endings\./);
  await app.press('Show this level', panel());
  assert.equal(panel(), null, 'closed by going to the levels');
  assert.equal(app.world.settings.notes_seen, '2026-12-levels-2');
  const root = app.page('library');
  assert.deepEqual(root.querySelectorAll('.card').map((node) => node.dataset.slug), ['two']);
  assert.match(root.querySelector('#library-only').textContent, /the news is about/);
  // The next start: the same notes are not shown again; new ones are.
  const again = await boot({ notes, settings: app.world.settings });
  assert.equal(again.document.getElementById('library-notes'), null);
  const newer = await boot({ notes: Object.assign({}, notes, { id: '2027-01-levels-3' }), settings: app.world.settings });
  assert.ok(newer.document.getElementById('library-notes'));
  await newer.press('Close', newer.document.getElementById('library-notes'));
  assert.equal(newer.document.getElementById('library-notes'), null);
  assert.equal(newer.world.settings.notes_seen, '2027-01-levels-3');
  // A remote config without notes, as every one before them: no panel.
  const plain = await boot();
  assert.equal(plain.document.getElementById('library-notes'), null);
});

test('a copy installed before the app remembered versions is offered the update when it arrived before the new version was published', async () => {
  const before = Date.parse('2026-11-01T12:00:00Z') / 1000;
  const app = await boot({ levels: [level('one', { version: '1.1.0', updated: '2026-12-05' }), level('two', { version: '1.1.0', updated: '2026-12-05' }), level('three', { version: '1.1.0' })],
    installed: [Object.assign(copyOf('one', ''), { arrived: before }), Object.assign(copyOf('two', ''), { arrived: Date.parse('2026-12-04T20:00:00Z') / 1000 }),
      Object.assign(copyOf('three', ''), { arrived: before })] });
  const root = app.page('library');
  const badge = (slug) => root.querySelectorAll('.card').find((node) => node.dataset.slug === slug).querySelector('.badge').textContent;
  assert.deepEqual(['one', 'two', 'three'].map(badge), ['Update available', 'Installed', 'Installed']);
  await app.openLevel('one');
  assert.match(root.querySelector('#level-installed').textContent, /A newer version \(1\.1\.0\) was published on 5 Dec 2026; yours was installed before that\./);
  assert.doesNotMatch(root.querySelector('#level-update').textContent, /You have version/, 'no version is claimed for the installed copy');
  assert.ok(app.button('Update', root));
});

// ---------------------------------------------------------------- My levels: levels the person built

const openMine = async (app) => { await app.document.getElementById('tab-mine').click(); await flush(); return app.page('mine'); };
const mineRow = (app, id) => app.page('mine').querySelectorAll('.mine-entry').find((node) => node.dataset.id === id);

test('My levels lists the levels the person built, with what each is and whether it is on the headset', async () => {
  const app = await boot({
    mine: [
      mineEntry('a', { installs: { Q1: { sha256: 'sha-a' } }, has_cover: true, packs: [{ id: 'me.sentinels', name: 'Sentinels', author: 'Me' }, { id: 'kit', name: 'Marines', builtin: true }] }),
      mineEntry('b', { installs: { Q1: { sha256: 'older' } }, revision: 3, updated: 1765411200 }),
      mineEntry('c', { kind: 'stock', requires: [] }),
    ],
    installed: [{ name: 'Gunkata-my_a.zip', location: 'zip', title: 'Built a' }, { name: 'gunkata-my_b', location: 'mix', title: 'Built b' }],
  });
  const root = await openMine(app);
  assert.ok(root.classList.contains('current'));
  assert.ok(app.commands('my_levels').length >= 2, 'read at launch and when the page opens');
  assert.match(root.querySelector('#mine-private').textContent, /has your song in it\. Gunkata never uploads it or sends it to anyone/);
  assert.equal(root.querySelector('#mine-command').textContent, 'python3 tools/add_to_app.py "local-scenes/Song - World.zip"');
  const a = mineRow(app, 'a');
  assert.match(a.textContent, /Built a/);
  assert.match(a.textContent, /Built by you/);
  assert.match(a.textContent, /Gunkata level/);
  assert.match(a.querySelector('.mine-kind').textContent, /needs Gunkata set up on your game/);
  assert.equal(a.querySelector('.mine-packs').textContent, 'Its own enemies: Sentinels by Me.', 'only its own packs, not the kit’s');
  assert.match(a.querySelector('.mine-state').textContent, /^Installed This build is on your headset/);
  assert.match(a.querySelector('.mine-dates').textContent, /^Added 2025-12-09$/);
  assert.deepEqual(app.commands('my_level_cover'), [{ id: 'a' }], 'only a level with a cover asks for it');
  assert.ok(app.button('Reinstall', a) && app.button('Remove from headset', a) && app.button('Submit this level', a) && app.button('Remove from My levels', a));
  const b = mineRow(app, 'b');
  assert.match(b.querySelector('.mine-state').textContent, /^Installed: a newer build is ready/, 'names are compared ignoring case');
  assert.match(b.querySelector('.mine-dates').textContent, /Updated 2025-12-11 \(build 3\)/);
  assert.ok(app.button('Install the newer build', b));
  const c = mineRow(app, 'c');
  assert.match(c.textContent, /Stock-game level/);
  assert.match(c.querySelector('.mine-kind').textContent, /plays on the unmodified game/);
  assert.match(c.querySelector('.mine-state').textContent, /^Not installed/);
  assert.ok(app.button('Install', c) && !app.button('Remove from headset', c));
  assert.ok(!app.button('Submit this level', c), 'the library takes Gunkata levels only');
  assert.ok(c.querySelector('.poster').classList.contains('empty'), 'no cover: the title on a plain ground');
});

test('a title with HTML in it is shown as text', async () => {
  const app = await boot({ mine: [mineEntry('x', { title: '<img src=x onerror=alert(1)><b>Bold</b>', artist: '<i>me</i>' })] });
  await openMine(app);
  const row = mineRow(app, 'x');
  assert.match(row.querySelector('.mine-title').textContent, /^<img src=x onerror=alert\(1\)><b>Bold<\/b>$/);
  assert.equal(row.querySelectorAll('b').length, 0);
  assert.equal(row.querySelectorAll('i').length, 0);
  assert.ok(row.querySelectorAll('img').every((node) => !/onerror/.test(node.getAttribute('src') || '')));
});

test('"Add a level I built" asks for the ZIP and says what came of it', async () => {
  const app = await boot({ mine: [] });
  const root = await openMine(app);
  assert.ok(root.querySelector('#mine-empty'));
  app.world.picked = null;
  await app.press('Add a level I built', root);
  assert.equal(app.commands('my_level_add').length, 0, 'the dialog was closed: nothing happens');
  app.world.picked = '/Users/me/levels/Song - World.zip';
  await app.press('Add a level I built', root);
  assert.deepEqual(app.commands('my_level_add').pop(), { path: '/Users/me/levels/Song - World.zip' });
  assert.equal(root.querySelector('#mine-added').textContent, 'Added: Built new.');
  app.world.addResult = { entry: mineEntry('new'), outcome: 'updated' };
  await app.press('Add a level I built', root);
  assert.equal(root.querySelector('#mine-added').textContent, 'Updated: this replaces the build you added before.');
  app.world.addResult = { entry: mineEntry('new'), outcome: 'same' };
  await app.press('Add a level I built', root);
  assert.equal(root.querySelector('#mine-added').textContent, 'This exact build is already in My levels.');
  app.world.addFails = { code: 'no_audio', message: 'This ZIP has no song in it: it looks like a level that was already packed for sharing.', hint: 'Add the ZIP the builder wrote.' };
  await app.press('Add a level I built', root);
  assert.ok(!root.querySelector('#mine-added'));
  const error = root.querySelector('#mine-add-error');
  assert.match(error.textContent, /no song in it: it looks like a level that was already packed for sharing/);
  assert.match(error.textContent, /Add the ZIP the builder wrote\./);
});

test('Install starts the "install_mine" job; "Replace" and the enemy question send it again with the answer', async () => {
  const app = await boot({ mine: [mineEntry('a')], installed: [] });
  const root = await openMine(app);
  await app.press('Install', mineRow(app, 'a'));
  assert.deepEqual(app.jobs('install_mine').pop(), { kind: 'install_mine', serial: 'Q1', request: { slug: 'a', replace_existing: false, allow_rebuild: false, serial: 'Q1', target: '' },
    draft: null, target: null });
  const panel = root.querySelector('#mine-job');
  assert.ok(panel && panel.querySelector('.steps'), 'the steps are on the page');
  assert.ok(app.button('Cancel', panel));
  assert.ok(app.activity().classList.contains('hidden'), 'its own panel is in view');
  await app.fail({ code: 'already_installed', message: 'A level of that name is already on the headset.', hint: '' }, 'install_mine');
  await app.press('Replace', root);
  assert.deepEqual(app.jobs('install_mine').pop().request, { slug: 'a', replace_existing: true, allow_rebuild: false, serial: 'Q1', target: '' });
  await app.fail({ code: 'needs_pack_rebuild', message: 'This level brings its own enemies. Add them to your game?', hint: '' }, 'install_mine');
  assert.ok(root.querySelector('#pack-rebuild'));
  await app.press('Rebuild my game file and send the level', root);
  assert.deepEqual(app.jobs('install_mine').pop().request, { slug: 'a', replace_existing: true, allow_rebuild: true, serial: 'Q1', target: '' });
  // Done: the list of what is on the headset and My levels are read again.
  const before = app.commands('my_levels').length;
  app.world.installed = [{ name: 'Gunkata-my_a.zip', location: 'zip' }];
  app.world.mine = [mineEntry('a', { installs: { Q1: { sha256: 'sha-a' } } })];
  await app.finish({ kind: 'install_mine' });
  assert.ok(app.commands('my_levels').length > before);
  assert.match(root.textContent, /Installed\./);
  assert.match(mineRow(app, 'a').querySelector('.mine-state').textContent, /^Installed This build is on your headset/);
});

test('"Remove from headset" removes the copy the installed list shows; "Remove from My levels" asks first and keeps the files', async () => {
  const app = await boot({ mine: [mineEntry('a', { installs: { Q1: { sha256: 'sha-a' } } })], installed: [{ name: 'Gunkata-my_a', location: 'mix' }],
    orphans: [{ id: 'me.sentinels', name: 'Sentinels' }] });
  const root = await openMine(app);
  await app.press('Remove from headset', mineRow(app, 'a'));
  assert.deepEqual(app.commands('remove_installed').pop(), { name: 'Gunkata-my_a', location: 'mix', serial: 'Q1' });
  assert.match(root.querySelector('#mine-orphans').textContent, /Its enemies are still in your game: Sentinels/);
  assert.match(mineRow(app, 'a').querySelector('.mine-state').textContent, /^Not installed/);
  await app.press('Keep them', root);
  assert.ok(!root.querySelector('#mine-orphans'));
  app.world.confirmAnswer = false;
  await app.press('Remove from My levels', mineRow(app, 'a'));
  const asked = app.commands('dialog.confirm').pop().text;
  assert.match(asked, /Only the app’s copy is deleted\. The ZIP you built stays where it is, and a copy on your headset stays too/);
  assert.equal(app.commands('my_level_remove').length, 0, 'no: nothing is removed');
  app.world.confirmAnswer = true;
  await app.press('Remove from My levels', mineRow(app, 'a'));
  assert.deepEqual(app.commands('my_level_remove'), [{ id: 'a' }]);
  assert.ok(!mineRow(app, 'a'));
});

test('files the hand-off folder could not give are listed until dismissed', async () => {
  const app = await boot({ mine: [], rejected: [
    { name: 'broken.zip', message: 'This is not a level: it has no level.pw.', hint: 'Your original file was not touched.', when: 1 },
    { name: 'other.zip', message: 'Not a ZIP.', hint: '', when: 2 }] });
  const root = await openMine(app);
  const list = root.querySelector('#mine-rejected');
  assert.match(list.textContent, /2 levels handed to the app could not be added/);
  assert.match(list.textContent, /broken\.zip.*This is not a level: it has no level\.pw\..*Your original file was not touched\./);
  await app.press('Dismiss', list.querySelectorAll('.mine-rejected')[0]);
  assert.deepEqual(app.commands('my_levels_dismiss').pop(), { name: 'broken.zip' });
  assert.equal(root.querySelectorAll('.mine-rejected').length, 1);
  app.world.rejected.push({ name: 'third.zip', message: 'Too big.', hint: '', when: 3 });
  await app.document.getElementById('tab-library').click();
  await flush();
  await openMine(app);
  await app.press('Dismiss all', app.page('mine'));
  assert.deepEqual(app.commands('my_levels_dismiss').pop(), { name: null });
  assert.ok(!app.page('mine').querySelector('#mine-rejected'));
});

test('a level an assistant hands over while the window is away is announced when it comes back, and the tab says so', async () => {
  const app = await boot({ mine: [] });
  const reads = () => app.commands('my_levels').length;
  const atLaunch = reads();
  assert.equal(atLaunch, 1, 'read once at launch');
  app.world.inbox = [{ id: 'fresh', title: 'Fresh - World', outcome: 'added' }, { id: 'old', title: 'Old - World', outcome: 'updated' }, { id: 'same', title: 'Same', outcome: 'same' }];
  app.world.mine = [mineEntry('fresh', { title: 'Fresh - World' }), mineEntry('old', { title: 'Old - World', has_previous: true, previous_sha256: 'sha-before', updated_from: 'inbox' })];
  await app.focus();
  assert.equal(reads(), atLaunch, 'not again within a few seconds of the last read');
  app.later(10000);
  await app.focus();
  assert.equal(reads(), atLaunch + 1);
  const tab = app.document.getElementById('tab-mine');
  assert.ok(tab.classList.contains('news'), 'the tab shows there is something new');
  assert.match(tab.getAttribute('aria-label'), /new levels/);
  const root = await openMine(app);
  assert.ok(!tab.classList.contains('news') && tab.getAttribute('aria-label') === null, 'until the page is opened');
  const said = root.querySelector('#mine-announce').querySelectorAll('p').map((node) => node.textContent);
  assert.deepEqual(said, ['Added from your assistant: Fresh - World', 'Updated from the hand-off folder: Old - World. The build you had before is kept.']);
  const news = root.querySelector('#mine-announce').querySelectorAll('.mine-news');
  assert.ok(!app.button('Restore previous build', news[0]), 'a level just added has nothing to restore');
  await app.press('Restore previous build', news[1]);
  assert.deepEqual(app.commands('my_level_restore'), [{ id: 'old' }]);
  assert.ok(mineRow(app, 'fresh'));
});

test('on Steam a level of one\'s own is installed in Pistol Whip and removed from the game', async () => {
  const app = await boot({ steamSupported: true, noHeadset: true, steam: STEAM_SET_UP, settings: Object.assign({}, STEAM_SETTINGS, { setup_done: true, target: 'steam' }),
    mine: [mineEntry('a', { installs: { 'steam-pc': { sha256: 'sha-a' } } }), mineEntry('b')], installed: [{ name: 'Gunkata-my_a', location: 'mix' }] });
  const root = await openMine(app);
  assert.match(mineRow(app, 'a').querySelector('.mine-state').textContent, /^Installed This build is in your game/);
  assert.ok(!/headset/i.test(root.querySelectorAll('.mine-entry').map((node) => node.textContent).join(' ')), 'no headset words on Steam');
  await app.press('Install', mineRow(app, 'b'));
  const job = app.jobs('install_mine').pop();
  assert.equal(job.target, 'steam');
  assert.equal(job.serial, '');
  assert.deepEqual(job.request, { slug: 'b', replace_existing: false, allow_rebuild: false, serial: '', target: 'steam' });
  await app.fail({ code: 'needs_pack_rebuild', message: 'This level brings its own enemies.', hint: '' }, 'install_mine');
  assert.ok(app.button('Add them and install the level', root));
  await app.press('Not now', root);
  await app.press('Remove from game', mineRow(app, 'a'));
  assert.match(app.commands('dialog.confirm').pop().text, /from Pistol Whip\?/);
  assert.deepEqual(app.commands('remove_installed').pop(), { name: 'Gunkata-my_a', location: 'mix', serial: '', target: 'steam' });
});

test('"Submit this level" opens the Submit page with the app\'s copy of the level chosen', async () => {
  const app = await boot({ mine: [mineEntry('a')] });
  await openMine(app);
  await app.press('Submit this level', mineRow(app, 'a'));
  assert.deepEqual(current(app), ['submit']);
  assert.deepEqual(app.commands('submit_describe').pop(), { level: '/data/my-levels/levels/a/level.zip' });
  assert.match(app.page('submit').textContent, /\/data\/my-levels\/levels\/a\/level\.zip/);
  assert.ok(app.button('← Back to My levels'));
});

test('a level that keeps its earlier build offers to restore it, and the install state follows the build it holds', async () => {
  const app = await boot({
    mine: [mineEntry('a', { has_previous: true, previous_sha256: 'sha-before', previous_updated: 1765238400, updated: 1765411200, revision: 2, updated_from: 'button',
      installs: { Q1: { sha256: 'sha-before' } } }), mineEntry('b')],
    installed: [{ name: 'Gunkata-my_a', location: 'mix' }],
  });
  const root = await openMine(app);
  const a = mineRow(app, 'a');
  assert.equal(a.querySelector('.mine-previous').textContent, 'Updated 2025-12-11: you added a newer build. The build from before is kept.');
  assert.match(a.querySelector('.mine-state').textContent, /^Installed: a newer build is ready/);
  assert.ok(!app.button('Restore previous build', mineRow(app, 'b')) && !mineRow(app, 'b').querySelector('.mine-previous'), 'only with a kept build');
  const before = app.commands('my_levels').length;
  await app.press('Restore previous build', a);
  assert.deepEqual(app.commands('my_level_restore'), [{ id: 'a' }]);
  assert.ok(app.commands('my_levels').length > before, 'the list is read again');
  assert.equal(root.querySelector('#mine-restored').textContent, 'Restored the previous build of Built a. The newer one is kept: press Restore previous build again to go back to it.');
  assert.match(mineRow(app, 'a').querySelector('.mine-state').textContent, /^Installed This build is on your headset/, 'the build on the headset is the one it holds now');
  app.world.restoreFails = { code: 'no_previous', message: 'There is no earlier build of this level to go back to.', hint: 'Add the level again.' };
  await app.press('Restore previous build', mineRow(app, 'a'));
  assert.match(root.textContent, /There is no earlier build of this level to go back to\..*Add the level again\./);
});

test('an import that replaced an installed level says nothing in the game changed, in Steam words', async () => {
  const app = await boot({ steamSupported: true, noHeadset: true, steam: STEAM_SET_UP, settings: Object.assign({}, STEAM_SETTINGS, { setup_done: true, target: 'steam' }),
    mine: [mineEntry('a', { has_previous: true, previous_sha256: 'sha-before', updated_from: 'inbox', installs: { 'steam-pc': { sha256: 'sha-before' } } })],
    installed: [{ name: 'Gunkata-my_a', location: 'mix' }] });
  app.world.inbox = [{ id: 'a', title: 'Built a', outcome: 'updated' }];
  app.later(10000);
  await app.focus();
  const root = await openMine(app);
  const news = root.querySelector('#mine-announce');
  assert.equal(news.querySelector('p').textContent, 'Updated from the hand-off folder: Built a. The build you had before is kept. Nothing in your game changed.');
  assert.ok(app.button('Restore previous build', news));
  assert.match(mineRow(app, 'a').querySelector('.mine-previous').textContent, /from the hand-off folder \(your assistant or a terminal\)/);
  assert.match(mineRow(app, 'a').querySelector('.mine-state').textContent, /^Installed: a newer build is ready/);
});
