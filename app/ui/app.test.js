// The window itself (app.js) driven through a stand-in document and a stand-in backend.
// What is tested here is what the person sees and which backend commands a click leads to.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { makePage } = require('./testdom.js');

const PAGES = ['setup', 'device', 'library', 'installed', 'submit', 'maintainer', 'settings', 'about'];
const LINK = 'https://www.youtube.com/watch?v=charted';
const KIT = ['obstacleSet:Hidden', 'materials:Flat', 'materials:Paint', 'enemySet:Marines', 'enemySet:Programs'];
// The backend's `modkit_status`: the original game file (Gunkata not set up), and a game with Gunkata on it.
const MODKIT = { game: { installed: true, version: '1.6.0.2' }, supported_version: '1.6.0.2', version_supported: true,
  file: { kind: 'stock', sha256: 'aa', label: 'Original game file', features: [] }, backup_present: true, backup_path: '/data/modkit/backup/x.obb', built_present: false,
  patcher_found: true, patcher_version: '1', patcher_problem: '', gun_entry: false, kit_features: KIT };
const PATCHED = Object.assign({}, MODKIT, { file: { kind: 'patched', sha256: 'bb', label: 'Mod kit 1 built on this computer', features: KIT } });

function level(slug, extra) {
  return Object.assign({ slug, title: 'Song ' + slug + ' - Arena', description: 'A level.', song: { title: 'Song ' + slug, artist: 'Artist' },
    mapper: 'Mapper', duration_seconds: 180, tempo_bpm: 120, difficulties: ['Normal'], requires: [], sequences: ['A'], counts: { enemies: { Normal: 10 } },
    cover: slug + '/cover.png', previews: [], source: { kind: 'link', url: LINK }, tags: ['arena'], added: '2026-11-01',
    workout: { squats_per_minute: 2, leans_per_minute: 3, strikes_per_minute: 1, intensity: 8 }, page: 'https://o.github.io/r/index.html#' + slug,
    audio_included: false }, extra || {});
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
      song_helper: world.helper, song_cache_bytes: 0, song_cache_files: 0, repository: 'o/r', licences: ['own work', 'CC0-1.0'],
      motd: world.motd, update_required: world.updateRequired, api_base: '', features: {} }),
    devices: () => ({ adb: { found: true, help: [], name: 'adb', path: '/adb', version: '1' }, help: [], supported_modkit_version: '1.6.0.2',
      devices: [{ serial: 'Q1', usable: true, is_quest: true, model: 'Quest 3', game: { installed: true, version: '1.6.0.2' }, ownership: world.ownership }] }),
    update_status: () => world.update,
    update_check: () => { if (world.nextUpdate) world.update = Object.assign({}, world.update, world.nextUpdate); return world.update; },
    update_install: () => { world.update = Object.assign({}, world.update, { phase: 'downloading', downloaded: 0, total: 1000 }); },
    modkit_status: () => { if (world.modkitFails) throw world.modkitFails; return world.modkit; },
    load_library: () => ({ format: 3, title: 'Test library', levels: world.levels, ratings: { levels: world.ratings }, how: 'fresh', has_pages: true }),
    library_image: () => 'data:image/png;base64,',
    save_settings: (args) => { world.settings = Object.assign({}, args.settings); },
    song_plan: (args) => {
      const entry = world.levels.concat(world.reviews.map((item) => item.level)).find((item) => item.slug === args.slug);
      const plan = { source_url: (entry.source && entry.source.url) || '', helper_found: false, file: '' };
      if (entry.audio_included) return Object.assign(plan, { mode: 'included' });
      if (world.remembered[args.slug]) return Object.assign(plan, { mode: 'remembered', file: world.remembered[args.slug] });
      if (plan.source_url && world.settings.song_choice !== 'manual' && world.helper.found) return Object.assign(plan, { mode: 'fetch', helper_found: true });
      return Object.assign(plan, { mode: 'ask' });
    },
    song_helper: (args) => {
      if (world.helperFails) throw { code: 'helper_checksum', message: 'The downloaded helper does not match the checksum.', hint: 'It was thrown away.' };
      if (args.action === 'remove') world.helper = { found: false, installable: true };
      else world.helper = { found: true, path: '/data/tools/yt-dlp', version: args.action === 'update' ? '2026.12.24' : '2026.11.01', managed: true, installable: true };
      return world.helper;
    },
    start_job: (args) => (args.kind === 'patch' ? ['Check the headset and the game version', 'Back up your original game file to this computer', 'Build the patched game file on this computer',
      'Check the patched file', 'Stop the game and copy the patched file to the headset', 'Verify the copy on the headset']
      : args.kind === 'restore' ? ['Check the headset and the game version', 'Check the backup of your original game file', 'Stop the game and copy the original file to the headset', 'Verify the copy on the headset']
      : args.serial ? ['Get the level', 'Check the headset', 'Read the enemy movements from your game (once)', 'Get the song',
      'Match the song and build the level', 'Copy the level to the headset', 'Check the copy'] : ['Get the level', 'Save the ZIP']),
    cancel_job: () => {},
    open_url: () => {},
    reveal: () => {},
    clear_song_cache: () => {},
    review_list: () => world.reviews,
    submit_describe: () => { if (world.describeFails) throw world.describeFails; return { title: 'Mine - Stage', song_title: 'Mine', artist: 'Me', mapper: 'Me', description: 'Mine.', seconds: 100, requires: ['obstacleSet:Hidden'] }; },
    submit_prepare: () => world.submission,
  };
  const tauri = {
    core: { invoke: async (command, args) => {
      calls.push([command, args ? JSON.parse(JSON.stringify(args)) : {}]);
      if (!backend[command]) throw new Error('the test backend has no ' + command);
      return backend[command](args || {});
    } },
    dialog: { open: async () => { calls.push(['dialog.open', {}]); return world.picked; }, save: async () => '/out.zip', confirm: async () => true },
    event: { listen: (name, handler) => { (listeners[name] = listeners[name] || []).push(handler); } },
  };
  const window = { __TAURI__: tauri, addEventListener: () => {} };
  const context = vm.createContext({ window, document, console, setTimeout });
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
    emit: async (name, payload) => { for (const handler of listeners[name] || []) handler({ payload }); await flush(); },
    commands: (name) => calls.filter((call) => call[0] === name).map((call) => call[1]),
    openLevel: async (slug) => {
      const card = app.page('library').querySelectorAll('.card').find((node) => node.dataset.slug === slug);
      assert.ok(card, 'a card for ' + slug);
      await card.click();
      await flush();
    },
    finish: (result) => app.emit('job-finished', Object.assign({ kind: 'install', ok: true, result: { message: 'Installed.', audio: {} }, error: null }, result)),
    fail: (error) => app.emit('job-finished', { kind: 'install', ok: false, result: null, error }),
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
  await app.press('Cancel', overlay);
  assert.ok(!overlay.classList.contains('open'));
  await app.press('Send to headset');
  assert.ok(overlay.classList.contains('open') && overlay.querySelector('#song-helper-half'));
});

test('choosing Install installs the helper once; later sends go straight through', async () => {
  const app = await boot();
  await app.openLevel('one');
  await app.press('Send to headset');
  await app.press('Install', app.overlay());
  assert.deepEqual(app.commands('song_helper'), [{ action: 'install' }]);
  assert.equal(app.world.settings.song_choice, 'helper');
  assert.ok(!app.overlay().classList.contains('open'));
  const jobs = app.commands('start_job');
  assert.equal(jobs.length, 1);
  assert.equal(jobs[0].request.audio, '', 'no file: the backend fetches the song');
  assert.equal(jobs[0].request.slug, 'one');
  await app.finish();

  // Another level, later: one click, no dialog, no file picker.
  await app.press('← All levels');
  await app.openLevel('two');
  await app.press('Send to headset');
  assert.ok(!app.overlay().classList.contains('open'));
  assert.equal(app.commands('start_job').length, 2);
  assert.equal(app.commands('dialog.open').length, 0);
  assert.equal(app.commands('song_helper').length, 1, 'the helper is not installed twice');
});

test('a failed helper install stays in the dialog and says why', async () => {
  const app = await boot({ helperFails: true });
  await app.openLevel('one');
  await app.press('Send to headset');
  await app.press('Install', app.overlay());
  assert.ok(app.overlay().classList.contains('open'));
  assert.match(app.overlay().querySelector('#song-helper-half').textContent, /does not match the checksum/);
  assert.equal(app.commands('start_job').length, 0);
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
      assert.deepEqual(app.commands('song_helper'), [{ action: 'update' }]);
      assert.equal(app.commands('start_job').length, 2, 'and the send starts again');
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
  const progress = (step, state, detail) => app.emit('job-progress', { kind: 'install', step, total: 7, label: '', state, detail: detail || '' });
  for (const step of [1, 2, 3]) { await progress(step, 'running'); await progress(step, 'done', 'detail of step ' + step); }
  await progress(4, 'running');
  await progress(4, 'note', 'Fetching the song: 50.0%');
  const panel = app.page('library').querySelector('#send-panel');
  assert.equal(panel.querySelectorAll('.bar').length, 1);
  assert.equal(panel.querySelector('.bar').getAttribute('aria-valuenow'), '50');
  assert.equal(panel.querySelector('#send-stage').textContent, 'Get the song (50.0%)…');
  assert.ok(!panel.textContent.includes('detail of step'), 'no step list');
  await progress(4, 'done');
  await progress(5, 'running');
  await progress(5, 'done', 'It is the charted recording (rhythm match 0.98, tone match 1.00); it already lines up with the chart.');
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
  for (const part of ['Song one - Arena', 'Artist – Song one', 'mapped by Mapper', LINK, '2.0 squats, 3.0 leans and 1.0 strikes a minute', 'Version 1.2.0', '★ 4.3 (4 ratings)']) {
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

// ---------------------------------------------------------------- submitting and reviewing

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
  const draft = app.commands('submit_prepare')[0].draft;
  assert.equal(draft.source_url, LINK);
  assert.deepEqual(draft.tags, ['neon', 'city']);
  assert.equal(draft.include_audio, false);
  const problems = root.querySelector('#submit-problems').textContent;
  assert.match(problems, /did not pass 2 checks/);
  assert.match(problems, /No preview pictures could be drawn/);
  assert.match(problems, /The audio is over 192 kbit\/s/);
  assert.equal(app.button('Open submission page', root), undefined);

  app.world.submission = { ok: true, slug: 'mine-stage', title: 'Mine - Stage', file: '/data/submissions/mine-stage.gunkata-submission.zip', problems: [],
    issue_url: 'https://github.com/o/r/issues/new?template=level-submission.yml&title=Submission%3A%20Mine' };
  await app.press('Check the level and make the submission file', root);
  assert.match(root.querySelector('#submit-done').textContent, /mine-stage\.gunkata-submission\.zip/);
  assert.match(root.querySelector('#submit-done').textContent, /Drag the file into the box/);
  await app.press('Open submission page', root);
  assert.deepEqual(app.commands('open_url'), [{ url: app.world.submission.issue_url }]);
  await app.press('Show the file', root);
  assert.deepEqual(app.commands('reveal'), [{ path: app.world.submission.file }]);
});

test('the Maintainer page is hidden until switched on, and sends a submission as a labelled test level', async () => {
  const hidden = await boot();
  assert.ok(hidden.document.getElementById('tab-maintainer').classList.contains('hidden'));

  const item = { folder: '/index/review/12-sub', pack: '/index/review/12-sub/sub', issue: 12, author: 'someone', url: 'https://github.com/o/r/issues/12', fetched: '2026-11-29',
    ok: false, problems: [{ code: 'no_source', message: 'source is null' }], level: level('sub', { title: 'Sub - Stage' }) };
  const app = await boot({ reviews: [item], picked: '/music/sub.mp3',
    settings: { serial: 'Q1', setup_done: true, song_choice: 'manual', maintainer: true, review_dir: '/index/review', max_offset_seconds: 5 } });
  const tab = app.document.getElementById('tab-maintainer');
  assert.ok(!tab.classList.contains('hidden'));
  await tab.click();
  await flush();
  const root = app.page('maintainer');
  assert.match(root.textContent, /Sub - Stage/);
  assert.match(root.textContent, /#12 · someone/);
  assert.match(root.textContent, /1 problems/);
  await app.press('Open', root);
  assert.match(root.textContent, /REVIEW – Sub - Stage/);
  assert.match(root.textContent, /does not say where its recording can be found/);
  assert.deepEqual(app.commands('library_image').filter((call) => call.review).map((call) => call.path), ['12-sub/sub/cover.png']);
  await app.press('Send to headset as a test', root);
  const request = app.commands('start_job')[0].request;
  assert.equal(request.review, '/index/review/12-sub');
  assert.equal(request.audio, '/music/sub.mp3');
  assert.equal(app.commands('song_plan')[0].review, '/index/review/12-sub');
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
  await app.press('Update helper', root);
  await app.press('Remove helper', root);
  assert.deepEqual(app.commands('song_helper').map((call) => call.action), ['install', 'update', 'remove']);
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
  assert.deepEqual(note.querySelectorAll('p').map((node) => node.textContent).slice(0, 3), Note.paragraphs.slice(0, 3));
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
  assert.ok(app.button('Patch my game', root).disabled && app.button('Cancel', root));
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
  assert.match(app.page('library').querySelector('#kit-notice').textContent, /needs a newer version of the Gunkata app.*enemySet:Wraiths/);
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
  assert.equal(app.commands('submit_prepare')[0].draft.level_version, '1.0.0');
});

test('who the app is for is said on the welcome note and on the About page', async () => {
  const app = await boot({ disk: { seen: false, otherData: false } });
  const text = app.document.getElementById('welcome').querySelector('.audience').textContent;
  assert.match(text, /owners of the Meta Quest Store version/);
  assert.match(text, /Other platforms and other copies of the game are not supported/);
  assert.match(text, /no help obtaining the game any other way/);
  assert.match(text, /Steam, are welcome/);
  await app.document.getElementById('tab-about').click();
  await flush();
  assert.equal(app.page('about').querySelector('.audience').textContent, text);
});
