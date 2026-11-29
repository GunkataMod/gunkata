(function () {
  const scenario = (location.hash || '#library').slice(1);
  const IDX = window.GK_INDEX;   // file:// address of a folder holding index.json, covers and previews (shoot.sh sets it)
  const KIT = ['obstacleSet:Hidden', 'materials:Flat', 'materials:Paint', 'enemySet:Marines', 'enemySet:Programs'];
  const modkit = { game: { installed: true, version: '1.6.0.2' }, supported_version: '1.6.0.2', version_supported: true,
    file: { kind: 'patched', sha256: 'bb', label: 'Mod kit 1 built on this computer', features: KIT }, backup_present: true,
    backup_path: '/Users/you/Library/Application Support/Gunkata/modkit/backup/main.2105.com.cloudheadgames.pistolwhip.obb', built_present: true,
    patcher_found: true, patcher_version: '1', patcher_problem: '', gun_entry: false, kit_features: KIT };
  const settings = { serial: '2G0YC1ZF8B07XX', setup_done: true, song_choice: 'helper', maintainer: false, review_dir: '', index_source: '', adb_path: '', max_offset_seconds: 5 };
  const update = { current: '0.1.0', automatic: true, supported: true, phase: 'idle', available: null, last_check: Math.floor(Date.now() / 1000) - 3600, last_error: '', downloaded: 0, total: null };
  const listeners = {};
  const emit = (name, payload) => (listeners[name] || []).forEach((fn) => fn({ payload }));
  let library = null;
  const first = scenario === 'welcome';
  let welcomeGiven = false;
  const backend = {
    overview: () => ({ welcome: first && !welcomeGiven && (welcomeGiven = true), repository_url: 'https://github.com/mikecerisano/gunkata', tip_url: '',
      licences_url: 'https://github.com/mikecerisano/gunkata/blob/main/app/THIRD_PARTY.md', settings, data_dir: '/Users/you/Library/Application Support/Gunkata',
      adb: { found: true, help: [] }, public_library: true, version: '0.1.0',
      song_helper: { found: true, path: '/Users/you/Library/Application Support/Gunkata/tools/yt-dlp', version: '2026.11.01', managed: true, installable: true, problem: '' },
      song_cache_bytes: 21400000, song_cache_files: 3, repository: 'mikecerisano/gunkata-levels', licences: ['own work', 'CC0-1.0', 'CC-BY-4.0'],
      motd: '', update_required: false, api_base: '', features: {} }),
    devices: () => ({ adb: { found: true, help: [], name: 'adb', path: '/adb', version: '35.0.2' }, help: [], supported_modkit_version: '1.6.0.2',
      devices: [{ serial: '2G0YC1ZF8B07XX', usable: true, is_quest: true, model: 'Quest 3', game: { installed: true, version: '1.6.0.2' },
        ownership: { ok: true, configured: true, message: '', reason: '', checks: [], overridden: false } }] }),
    update_status: () => update, update_check: () => update, update_install: () => {},
    modkit_status: () => modkit,
    load_library: () => library,
    library_image: (a) => IDX + a.path,
    save_settings: () => {},
    song_plan: (a) => ({ source_url: library.levels.find((l) => l.slug === a.slug).source.url, helper_found: true, file: '', mode: 'fetch' }),
    song_helper: () => ({ found: true }),
    start_job: (a) => (a.kind === 'patch' ? ['Check the headset and the game version', 'Back up your original game file to this computer', 'Build the patched game file on this computer', 'Check the patched file', 'Stop the game and copy the patched file to the headset', 'Verify the copy on the headset']
      : ['Get the level', 'Check the headset', 'Read the enemy movements from your game (once)', 'Get the song', 'Match the song and build the level', 'Copy the level to the headset', 'Check the copy']),
    job_status: () => ({ kind: '', running: false, steps: [] }),
    installed: () => [], remove_installed: () => {}, remove_older: () => {}, cancel_job: () => {}, open_url: () => {}, reveal: () => {}, clear_song_cache: () => {},
    review_list: () => [], submit_describe: () => null, submit_prepare: () => null,
  };
  window.__TAURI__ = {
    core: { invoke: async (c, a) => { if (!backend[c]) { console.log('NO BACKEND ' + c); throw new Error('no ' + c); } return backend[c](a || {}); } },
    dialog: { open: async () => null, save: async () => null, confirm: async () => true },
    event: { listen: (name, fn) => { (listeners[name] = listeners[name] || []).push(fn); } },
  };
  const req = new XMLHttpRequest();
  req.open('GET', IDX + 'index.json', false); req.send();
  const idx = JSON.parse(req.responseText);
  library = { format: 3, title: idx.title, levels: idx.levels, how: 'fresh', has_pages: true, ratings: { levels: {
    'derezzed-grid-pursuit': { average: 4.6, count: 5, thread: '' }, 'genesis-hotel-after-hours': { average: 4.4, count: 5, thread: '' },
    'for-the-emperor-scrap-basilica': { average: 4.8, count: 4, thread: '' } } } };
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const btn = (label, root) => Array.from((root || document).querySelectorAll('button')).find((b) => b.textContent.trim().startsWith(label));
  window.addEventListener('load', async () => {
    await wait(600);
    const tab = (n) => document.querySelector('.tab[data-page="' + n + '"]').click();
    try {
      if (scenario === 'library' ) tab('library');
      if (scenario === 'make') { tab('make'); await wait(200);
        const ins = document.querySelectorAll('#page-make input[type=text], #page-make textarea');
        const set = (el, v) => { el.value = v; el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true })); };
        if (ins[0]) set(ins[0], '~/Music/song.mp3'); if (ins[1]) set(ins[1], 'a storm at sea, lighthouses, a kraken on the biggest drop'); }
      if (scenario === 'settings') tab('settings');
      if (scenario === 'setup') tab('setup');
      if (scenario === 'detail' || scenario === 'send') {
        tab('library'); await wait(400);
        const cards = Array.from(document.querySelectorAll('#page-library .card'));
        (cards.find((c) => /Basilica/.test(c.textContent)) || cards[0]).click(); await wait(400);
      }
      if (scenario === 'send') {
        btn('Send to headset').click(); await wait(400);
        const p = (step, state, detail, fraction) => emit('job-progress', { kind: 'install', step, total: 7, label: '', state, detail: detail || '', fraction: fraction == null ? null : fraction });
        p(1, 'running'); p(1, 'done'); p(2, 'running'); p(2, 'done', 'Quest 3, Pistol Whip 1.6.0.2'); p(3, 'skipped'); p(4, 'running'); p(4, 'done', 'Fetched from the link the level was built with');
        p(5, 'running'); p(5, 'note', 'Lining the song up with the chart', 0.62);
      }
    } catch (e) { document.title = 'ERR ' + e.message; console.log('ERR', e.message); }
    await wait(700);
    document.title = 'ready';
  });
})();
