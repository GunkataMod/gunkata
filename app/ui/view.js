// Pure helpers: no window, no backend. Tested with `node --test ui/`.
(function (root) {
  'use strict';

  function clock(seconds) {
    const whole = Math.round(seconds || 0);
    return Math.floor(whole / 60) + ':' + String(whole % 60).padStart(2, '0');
  }

  const FEATURE_NAMES = {
    'obstacleSet:Hidden': 'hidden obstacles',
    'enemySet:Marines': 'Marine enemies',
    'enemySet:Programs': 'Program enemies',
    'materials:Paint': 'painted props',
    'materials:Flat': 'flat-colour props',
  };

  function featureName(feature) {
    if (FEATURE_NAMES[feature]) return FEATURE_NAMES[feature];
    // Enemies and colours that come from a pack are called by their own name.
    const set = /^enemySet:(.+)$/.exec(feature);
    if (set) return set[1] + ' enemies';
    const material = /^material:.*_([A-Za-z0-9]+)$/.exec(feature);
    return material ? 'the colour ' + material[1] : feature;
  }

  // The enemy packs a level brings itself (the kit's own, Marines and Programs, are part of every Gunkata game).
  function ownPacks(level) {
    return ((level && level.packs) || []).filter((pack) => !pack.builtin);
  }

  // What a level needs of Gunkata itself: its features without the ones its own packs provide. The app adds those
  // packs to the game when the level is sent, so they are never a reason to set up or update.
  function levelNeeds(level) {
    const provided = [];
    for (const pack of ownPacks(level)) {
      for (const name of pack.enemy_sets || []) provided.push('enemySet:' + name);
      for (const name of pack.prop_materials || []) provided.push('material:' + name);
    }
    return ((level && level.requires) || []).filter((feature) => !provided.includes(feature));
  }

  // "Sentinels by Someone": a pack as a person reads it. `stats` adds what a maintainer looks at.
  function packLine(pack, stats) {
    const sets = (pack.enemy_sets || []).join(', ');
    const parts = [(pack.name || pack.id) + (pack.author ? ' by ' + pack.author : '')];
    if (stats) {
      if (sets) parts.push('enemy set ' + sets);
      if (pack.triangles) parts.push(Number(pack.triangles).toLocaleString('en-US') + ' triangles');
      if (pack.bytes) parts.push(sizeText(pack.bytes));
      parts.push(pack.id + ' ' + (pack.version || ''));
    }
    return parts.join(' · ');
  }

  function sizeText(bytes) {
    if (bytes >= 1048576) return (bytes / 1048576).toFixed(1) + ' MB';
    return Math.max(1, Math.ceil(bytes / 1024)) + ' KB';
  }

  // The one question a level with enemies of its own asks before its first send (core/src/packs.rs, REBUILD_QUESTION).
  const REBUILD_TIME = 'Gunkata rebuilds your game file and copies it to the headset (about 1.5 GB). This usually takes one to two minutes.';
  const REBUILD_QUESTION = 'This level adds new enemies to your game. ' + REBUILD_TIME;
  // The same on the Steam copy of the game (core/src/steam.rs, REBUILD_QUESTION).
  const REBUILD_TIME_STEAM = 'Gunkata sets itself up again in your game\'s files with them, from your original files. This usually takes a minute or two.';

  function songLine(level) {
    return [level.song && level.song.artist, level.song && level.song.title].filter(Boolean).join(' – ');
  }

  // ---------------------------------------------------------------- the library list: search, filter, sort

  // Everything a search looks through, lower case.
  function searchText(level) {
    return [level.title, level.song && level.song.title, level.song && level.song.artist, level.mapper, level.description,
      (level.tags || []).join(' ')].filter(Boolean).join(' ').toLowerCase();
  }

  // ---------------------------------------------------------------- the workout: plain facts and an intensity word

  // Where Pistol Whip's own Hard levels lie: the 10th percentile, the median and the 90th percentile of 43 of
  // them, from tools/official_study/flow_reference.json ("enemies/min" and "body moves/min"). tools/share_level.py
  // holds the same figures and the same rule for the library's web page; a test on each side reads that file.
  const HARD_LEVELS = { enemies: [53.31, 64.54, 77.71], moves: [2.95, 11.36, 25.42] };
  const INTENSITIES = [['light', 'Light'], ['moderate', 'Moderate'], ['high', 'High']];

  // Enemies a minute: the enemies of the level's chart (of its largest, when it has several difficulties) over
  // its length. Null when the level does not say.
  function enemiesPerMinute(level) {
    const counts = Object.values((level && level.counts && level.counts.enemies) || {}).filter((count) => typeof count === 'number');
    const seconds = level && level.duration_seconds;
    if (!counts.length || !(seconds > 0)) return null;
    return Math.max(...counts) * 60 / seconds;
  }

  // Squats and leans a minute: the body moves the workout summary counts (moments with a bar to duck under, or a
  // pillar on one side). They match the "body moves" the reference counts in the game's own levels.
  function movesPerMinute(level) {
    const workout = level && level.workout;
    if (!workout || typeof workout.squats_per_minute !== 'number' || typeof workout.leans_per_minute !== 'number') return null;
    return workout.squats_per_minute + workout.leans_per_minute;
  }

  // The intensity word, from enemies a minute (E) and squats and leans a minute (M), each set against the game's
  // own Hard levels: "high" when either is at or above their 90th percentile, or both are above their median;
  // "light" when both are below their median; "moderate" otherwise. Null without both numbers.
  function intensity(level) {
    const enemies = enemiesPerMinute(level);
    const moves = movesPerMinute(level);
    if (enemies == null || moves == null) return null;
    const [, enemiesMid, enemiesTop] = HARD_LEVELS.enemies;
    const [, movesMid, movesTop] = HARD_LEVELS.moves;
    if (enemies >= enemiesTop || moves >= movesTop || (enemies > enemiesMid && moves > movesMid)) return 'high';
    if (enemies < enemiesMid && moves < movesMid) return 'light';
    return 'moderate';
  }

  function intensityName(key) {
    return (INTENSITIES.find((item) => item[0] === key) || [key, ''])[1];
  }

  // Why the level has its word, in one sentence.
  function intensityReason(level) {
    const word = intensity(level);
    if (!word) return '';
    const enemies = enemiesPerMinute(level);
    const moves = movesPerMinute(level);
    const typical = 'a typical Hard level of Pistol Whip itself';
    if (word === 'high' && moves >= HARD_LEVELS.moves[2]) return 'More squats and leans than nine in ten of Pistol Whip’s own Hard levels.';
    if (word === 'high' && enemies >= HARD_LEVELS.enemies[2]) return 'More enemies than nine in ten of Pistol Whip’s own Hard levels.';
    if (word === 'high') return 'More enemies, and more squats and leans, than ' + typical + '.';
    if (word === 'light') return 'Fewer enemies, and fewer squats and leans, than ' + typical + '.';
    return (enemies > HARD_LEVELS.enemies[1] ? 'More enemies' : 'Fewer enemies') + ' than ' + typical + ', '
      + (moves > HARD_LEVELS.moves[1] ? 'and more squats and leans.' : 'but fewer squats and leans.');
  }

  const one = (value) => Number(value || 0).toFixed(1);

  // The two short lines on a library card: the intensity word, and squats a minute. Empty for a level without numbers.
  function workoutCard(level) {
    const word = intensity(level);
    if (!level || !level.workout) return [];
    return [word ? intensityName(word) + ' intensity' : '', one(level.workout.squats_per_minute) + ' squats a minute'].filter(Boolean);
  }

  // The full summary on a level's page: [label, value] pairs, in plain words.
  function workoutFacts(level) {
    const facts = [['Length', clock(level.duration_seconds)]];
    const word = intensity(level);
    if (word) facts.push(['Intensity', intensityName(word) + '. ' + intensityReason(level)]);
    const enemies = enemiesPerMinute(level);
    if (enemies != null) {
      const all = Math.max(...Object.values(level.counts.enemies).filter((count) => typeof count === 'number'));
      facts.push(['Enemies', one(enemies) + ' a minute (' + all + ' in all)']);
    }
    const workout = level.workout;
    if (workout) {
      facts.push(['Squats', one(workout.squats_per_minute) + ' a minute: bars to duck under'],
        ['Leans', one(workout.leans_per_minute) + ' a minute: pillars to lean past'],
        ['Strikes', one(workout.strikes_per_minute) + ' a minute: shield guards to hit by hand']);
    }
    return facts;
  }

  const INTENSITY_RULE = 'The intensity word sets enemies a minute, and squats and leans a minute, against Pistol Whip’s own Hard levels: '
    + 'high when either is above nine in ten of them or both are above the middle one, light when both are below the middle one, moderate otherwise.';

  // The squats-and-leans filter splits at the middle of the game's own Hard levels.
  const MOVES_SPLIT = HARD_LEVELS.moves[1];

  const NO_FILTERS = { tag: '', difficulty: '', audio: 'all', minSeconds: 0, maxSeconds: 0, query: '', intensity: '', moves: '', slugs: null };

  // `filter` is { tag, difficulty, audio ("all", "included", "link"), minSeconds, maxSeconds, query,
  // intensity ("", "light", "moderate", "high"), moves ("", "few", "many": squats and leans a minute below, or
  // at and above, MOVES_SPLIT), slugs (null, or only these levels: the ones with an update, or the ones some news is about) }.
  // Every word of the query must be somewhere in the level's text. Every level is a Gunkata level: there is
  // no filter for what a level needs of the game.
  function filterLevels(levels, filter) {
    const f = Object.assign({}, NO_FILTERS, filter || {});
    const words = String(f.query || '').toLowerCase().split(/\s+/).filter(Boolean);
    return levels.filter((level) => {
      if (Array.isArray(f.slugs) && !f.slugs.includes(level.slug)) return false;
      if (f.tag && !(level.tags || []).includes(f.tag)) return false;
      if (f.difficulty && !(level.difficulties || []).includes(f.difficulty)) return false;
      if (f.audio === 'included' && !level.audio_included) return false;
      if (f.audio === 'link' && level.audio_included) return false;
      if (f.minSeconds && level.duration_seconds < f.minSeconds) return false;
      if (f.maxSeconds && level.duration_seconds > f.maxSeconds) return false;
      // A level without workout numbers is left out by these two, and kept by every other filter.
      if (f.intensity && intensity(level) !== f.intensity) return false;
      if (f.moves) {
        const moves = movesPerMinute(level);
        if (moves == null || (f.moves === 'few' ? moves >= MOVES_SPLIT : moves < MOVES_SPLIT)) return false;
      }
      if (words.length) {
        const text = searchText(level);
        if (!words.every((word) => text.includes(word))) return false;
      }
      return true;
    });
  }

  // The tags and difficulties the filters offer: those some level has, in alphabetical order.
  function facets(levels) {
    const collect = (key) => Array.from(new Set(levels.flatMap((level) => level[key] || []))).sort();
    return { tags: collect('tags'), difficulties: collect('difficulties') };
  }

  const SORTS = [['newest', 'Newest'], ['title', 'Title'], ['artist', 'Artist'], ['length', 'Shortest first'], ['longest', 'Longest first'],
    ['tempo', 'Tempo'], ['intensity', 'Most intense first'], ['gentlest', 'Gentlest first'], ['squats', 'Most squats'], ['leans', 'Most leans'],
    ['rating', 'Rating']];
  const RANK = { light: 1, moderate: 2, high: 3 };

  // A new list in the chosen order. Levels that lack the value sorted by go last; ties are settled by title.
  function sortLevels(levels, key, ratings) {
    const rated = (level) => (ratings && ratings[level.slug]) || {};
    const text = (value) => String(value || '').toLowerCase();
    const by = {
      newest: (level) => [level.added ? 0 : 1, level.added ? -Date.parse(level.added) : 0],
      title: () => [0, 0],
      artist: (level) => [level.song && level.song.artist ? 0 : 1, text(level.song && level.song.artist)],
      length: (level) => [0, level.duration_seconds || 0],
      longest: (level) => [0, -(level.duration_seconds || 0)],
      tempo: (level) => [level.tempo_bpm ? 0 : 1, level.tempo_bpm || 0],
      // By the word, then within it by the workout summary's own score. Without the numbers: last, either way.
      intensity: (level) => [level.workout ? 0 : 1, -(RANK[intensity(level)] || 0), -((level.workout || {}).intensity || 0)],
      gentlest: (level) => [level.workout ? 0 : 1, RANK[intensity(level)] || 9, (level.workout || {}).intensity || 0],
      squats: (level) => [level.workout ? 0 : 1, -((level.workout || {}).squats_per_minute || 0)],
      leans: (level) => [level.workout ? 0 : 1, -((level.workout || {}).leans_per_minute || 0)],
      rating: (level) => [rated(level).average ? 0 : 1, -(rated(level).average || 0), -(rated(level).count || 0)],
    }[key] || (() => [0, 0]);
    const compare = (a, b) => (a < b ? -1 : a > b ? 1 : 0);
    return levels.map((level) => ({ level, keys: by(level).concat(text(level.title)) })).sort((a, b) => {
      for (let i = 0; i < a.keys.length; i += 1) {
        const order = compare(a.keys[i], b.keys[i]);
        if (order) return order;
      }
      return 0;
    }).map((item) => item.level);
  }

  // Which cards of a long list to draw: only the rows near what is on screen. `offset` is how far the top of
  // the list has scrolled above the top of the view. Returns the first and one-past-last item, and the heights
  // of the gaps that stand in for the rows not drawn. A list of 200 levels draws a few dozen cards.
  function windowRows(offset, viewHeight, rowHeight, columns, count, overscan) {
    columns = Math.max(1, columns | 0);
    const rows = Math.ceil(count / columns);
    const extra = overscan == null ? 2 : overscan;
    const firstRow = Math.max(0, Math.min(rows, Math.floor(Math.max(0, offset) / rowHeight) - extra));
    const lastRow = Math.max(firstRow, Math.min(rows, Math.ceil((Math.max(0, offset) + viewHeight) / rowHeight) + extra));
    return { first: firstRow * columns, last: Math.min(count, lastRow * columns), padTop: firstRow * rowHeight,
      padBottom: (rows - lastRow) * rowHeight, columns, rows };
  }

  // The library's wall of posters at a width: as many columns as fit cards of at least `minWidth`, the cards
  // sharing what is left, each a 9:16 poster with `body` pixels of lines under it. Whole pixels, so the rows the
  // grid leaves out above and below the ones it draws add up to exactly the rows it would have drawn.
  function posterGrid(width, minWidth, gap, body) {
    const columns = Math.max(1, Math.floor((width + gap) / (minWidth + gap)));
    const cardWidth = Math.max(1, (width - gap * (columns - 1)) / columns);
    const cardHeight = Math.round(cardWidth * 16 / 9) + body;
    return { columns, cardWidth, cardHeight, rowHeight: cardHeight + gap };
  }

  function ratingText(rating) {
    if (!rating || !rating.count || !rating.average) return 'Not rated yet';
    return '★ ' + Number(rating.average).toFixed(1) + ' (' + rating.count + (rating.count === 1 ? ' rating' : ' ratings') + ')';
  }


  function fileSize(bytes) {
    if (!bytes) return 'empty';
    return bytes < 1048576 ? Math.max(1, Math.round(bytes / 1024)) + ' KB' : (bytes / 1048576).toFixed(1) + ' MB';
  }

  // ---------------------------------------------------------------- the song

  // What "Send to headset" does next, from the backend's plan for the song and the user's standing choice:
  // "go" (the song is there or will be fetched: start), "pick" (the user always adds files: open the file
  // picker at once) or "dialog" (ask: install the helper, or get the file yourself).
  function songDecision(plan, settings) {
    if (plan.mode !== 'ask') return 'go';
    return settings && settings.song_choice === 'manual' ? 'pick' : 'dialog';
  }

  const SONG_FAILURES = {
    need_song: {},
    link_dead: { report: true },
    fetched_different_recording: { report: true },
    no_audio_format: { report: true },
    helper_outdated: { update: true },
    no_network: { retry: true },
    fetch_failed: { retry: true, update: true },
    no_helper: {},
    region_blocked: {},
  };

  // The lines of a text box, trimmed, without the empty ones: the Submit page's backup links.
  function splitLines(text) {
    return String(text || '').split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
  }

  // The recording a level needs, in words: "Artist - Title, 4:45 long (Album version)" (install.rs, recording_line).
  function recordingLine(level) {
    const name = songLine(level) || 'the song';
    const seconds = Number(level && level.duration_seconds) || 0;
    const whole = Math.round(Math.max(seconds, 0));
    let line = seconds > 0 ? name + ', ' + Math.floor(whole / 60) + ':' + String(whole % 60).padStart(2, '0') + ' long' : name;
    if (level && typeof level.release === 'string' && level.release.trim()) line += ' (' + level.release.trim() + ')';
    return line;
  }

  // Every link to a level's recording, in the order the app tries them: the level's own, then its backups.
  function sourceLinks(level) {
    const links = [];
    const add = (source) => {
      const url = source && source.kind === 'link' && typeof source.url === 'string' ? source.url : '';
      if (url.startsWith('https://') && !links.includes(url)) links.push(url);
    };
    add(level && level.source);
    for (const backup of ((level && level.backup_sources) || []).slice(0, 5)) add(backup);
    return links;
  }

  // A failed send that the song caused: what the dialog's "get it yourself" half says at its top and which
  // extra buttons it offers. Null for any other failure.
  function songFailure(error) {
    const known = error && SONG_FAILURES[error.code];
    if (!known) return null;
    return { reason: error.message, detail: error.hint || '', update: !!known.update, report: !!known.report, retry: !!known.retry };
  }

  // The steps of a send and of "Save as ZIP", as the backend names them (core/src/install.rs, HEADSET_STEPS and
  // SAVE_STEPS; a test there reads this file). They are drawn the moment the button is pressed, before the backend answers.
  const SEND_STAGES = ['Getting the level', 'Checking the headset', 'Reading the enemy movements from your game (once)', 'Getting the song',
    'Checking it is the right recording', 'Building the level', 'Sending to headset', 'Verifying'];
  const SAVE_STAGES = ['Getting the level', 'Reading the enemy movements from your game (once)', 'Getting the song',
    'Checking it is the right recording', 'Building the level', 'Saving the ZIP'];
  // A level installed on the Steam copy of the game (core/src/install.rs, STEAM_STEPS).
  const STEAM_STAGES = ['Getting the level', 'Checking your game', 'Reading the enemy movements from your game (once)', 'Getting the song',
    'Checking it is the right recording', 'Building the level', 'Adding it to Pistol Whip', 'Verifying'];

  // What a long operation is called while it runs, on the strip that is shown on every page.
  function jobTitle(kind, context, saveOnly, steam) {
    const name = context && context.level && context.level.title ? '\u201c' + context.level.title + '\u201d' : 'a level';
    return ({
      install: saveOnly ? 'Saving ' + name + ' as a ZIP' : steam ? 'Installing ' + name + ' in Pistol Whip' : 'Sending ' + name + ' to the headset',
      install_mine: steam ? 'Installing ' + name + ' in Pistol Whip' : 'Sending ' + name + ' to the headset',
      patch: 'Setting up Gunkata on your game',
      restore: 'Restoring your original game',
      helper_install: 'Installing the song helper',
      helper_update: 'Updating the song helper',
      submit: 'Checking your level and making the submission file',
      packs_sync: steam ? 'Setting Gunkata up again' : 'Rebuilding your game file',
    })[kind] || 'Working';
  }

  // The steps a job shows before the backend has named them: the known list for a send, with the first one running.
  function plannedSteps(kind, saveOnly, steam) {
    if (kind === 'install_mine') return (steam ? MINE_STEAM_STAGES : MINE_STAGES).map((label, index) => ({ label, state: index ? '' : 'running', detail: '', fraction: null }));
    if (kind !== 'install') return [];
    return (saveOnly ? SAVE_STAGES : steam ? STEAM_STAGES : SEND_STAGES).map((label, index) => ({ label, state: index ? '' : 'running', detail: '', fraction: null }));
  }

  // One bar for a job: how far it is, and what it is doing in plain words. `determinate` is true when the running
  // step knows how far it is (a copy of known size, a download): the bar then moves with it. Otherwise the bar
  // shows the finished steps and the window draws it as "working".
  function sendProgress(steps) {
    const total = steps.length || 1;
    const finished = steps.filter((step) => step.state === 'done' || step.state === 'skipped').length;
    const running = steps.find((step) => step.state === 'running');
    const failed = steps.find((step) => step.state === 'failed');
    const known = !!running && typeof running.fraction === 'number';
    const detail = running && running.detail ? running.detail : '';
    const fetching = /^Fetching the song: /.test(detail) ? ' (' + detail.replace(/^Fetching the song: /, '') + ')' : '';
    const part = running ? (known ? Math.max(0, Math.min(1, running.fraction)) : 0.5) : 0;
    return { percent: Math.round(((finished + part) / total) * 100),
      label: failed ? failed.label : running ? running.label + fetching : finished === total && steps.length ? 'Done' : 'Starting',
      detail: fetching ? '' : detail,
      determinate: known,
      state: failed ? 'failed' : finished === total && steps.length ? 'done' : 'running' };
  }

  // ---------------------------------------------------------------- the original game file

  // What to say about the player's original game file, from the backend's `modkit_status`.
  //   restore   "Restore original game" can work from this computer
  //   rebuild   Gunkata can be built (again) from here: the backup is here, or the headset has the original
  //   lines     plain sentences for the Settings page and the setup step; the last of them says what to do
  function originalNote(status) {
    if (!status || !status.file) return { restore: false, rebuild: false, elsewhere: false, lines: [] };
    const kind = status.file.kind;
    if (status.backup_present) {
      return { restore: kind !== 'stock', rebuild: true, elsewhere: false,
        lines: ['Backup of your original game file: on this computer, ' + status.backup_path + '. About 1.5 GB. The app never deletes or overwrites it.'] };
    }
    if (kind === 'patched') {
      return { restore: false, rebuild: false, elsewhere: true, lines: [
        'Your game already has Gunkata, set up from another computer or an earlier installation. Everything works: levels can be sent to this headset as it is.',
        '\u201cRestore original game\u201d is not available on this computer, because the original game file was not backed up here. The same goes for building Gunkata again (an update).',
        'To get the original back, either use \u201cRestore original game\u201d on the computer that set Gunkata up (its backup is there), or uninstall Pistol Whip on the headset and install it again from the store. The game\u2019s cloud save keeps your scores. After a reinstall, set Gunkata up here and this computer keeps the backup.'] };
    }
    if (kind === 'stock') {
      return { restore: false, rebuild: true, elsewhere: false,
        lines: ['Backup of your original game file: not made yet. It is saved to ' + status.backup_path + ' when Gunkata is set up. About 1.5 GB. The app never deletes or overwrites it.'] };
    }
    return { restore: false, rebuild: false, elsewhere: false, lines: [
      kind === 'missing' ? 'This computer has no backup of your original game file, and the game\u2019s data file is not on the headset.'
        : 'This computer has no backup of your original game file, and the file on the headset is not one the app knows.',
      'Uninstall Pistol Whip on the headset and install it again from the store (the game\u2019s cloud save keeps your scores), start it once, then press \u201cCheck again\u201d.'] };
  }

  // ---------------------------------------------------------------- levels on the headset

  // For the Installed page: under each level that is the newest copy, how many older copies of it are there too.
  function olderCopies(levels) {
    const counts = {};
    for (const level of levels) if (level.older && level.stem) counts[level.stem] = (counts[level.stem] || 0) + 1;
    const offered = {};
    return levels.map((level) => {
      const offer = !level.older && level.stem && counts[level.stem] && !offered[level.stem];
      if (offer) offered[level.stem] = true;
      return { level, older: !!level.older, tidy: offer ? counts[level.stem] : 0 };
    });
  }

  // ---------------------------------------------------------------- versions: what is installed, and what is newer

  // A level's version as numbers: "1.2.0" is [1, 2, 0], "1.2" is [1, 2, 0]. Null for anything that is not a version.
  function versionParts(text) {
    const found = /^\s*v?(\d{1,9})(?:\.(\d{1,9}))?(?:\.(\d{1,9}))?\s*$/.exec(text == null ? '' : String(text));
    return found ? [Number(found[1]), Number(found[2] || 0), Number(found[3] || 0)] : null;
  }

  // -1, 0 or 1 as `a` is older than, the same as or newer than `b`, number by number ("1.10.0" is newer than "1.9.0").
  // Null when either is not a version: then nothing is said about which is newer.
  function compareVersions(a, b) {
    const left = versionParts(a);
    const right = versionParts(b);
    if (!left || !right) return null;
    for (let i = 0; i < 3; i += 1) if (left[i] !== right[i]) return left[i] < right[i] ? -1 : 1;
    return 0;
  }

  // A library level on the game in use, from the backend's list of installed levels (`installed`):
  //   state      "none" (not there), "installed", or "update" (the library's version is newer than the installed one)
  //   installed  the installed version; "" when the app does not know it (copied by hand or by another tool, or sent
  //              by an app from before it remembered versions)
  //   available  the library's version, or ""
  //   updated    the day the library's version was published (YYYY-MM-DD), when the "update" comes from dates
  // When the app remembers which version it installed, the versions decide. A copy with no recorded version is
  // "update" only when the library says when this version was published (`updated`) and every copy's arrival time
  // is known (`arrived`, seconds) and the newest of them is before that day by more than a day (`arrivedBefore`).
  // Otherwise it is "installed": the app does not guess which is older.
  function installedState(level, installed) {
    const available = level && versionParts(level.version) ? String(level.version).trim() : '';
    const copies = (installed || []).filter((item) => level && item.stem && item.stem === level.slug);
    if (!copies.length) return { state: 'none', installed: '', available, updated: '' };
    const known = copies.map((item) => String(item.version || '').trim()).filter((version) => versionParts(version))
      .sort((a, b) => compareVersions(b, a))[0] || '';
    if (known) {
      const newer = !!available && compareVersions(available, known) > 0;
      return { state: newer ? 'update' : 'installed', installed: known, available, updated: '' };
    }
    const times = copies.map((item) => item.arrived);
    const timed = times.every((time) => typeof time === 'number' && time > 0);
    const before = timed && arrivedBefore(Math.max(...times), level.updated);
    return { state: before ? 'update' : 'installed', installed: '', available, updated: before ? level.updated : '' };
  }

  const DAY_MS = 86400000;

  // The copy arrived (`seconds` since 1970, UTC) before the day `day` (YYYY-MM-DD) was published, with a day's margin:
  // true only when it arrived before the start of the day before, in UTC, so that the publisher's time zone and the
  // player's cannot turn the same day into an update. False when either is missing or not a date.
  function arrivedBefore(seconds, day) {
    const found = /^(\d{4})-(\d{2})-(\d{2})$/.exec(typeof day === 'string' ? day : '');
    if (!found || typeof seconds !== 'number' || !(seconds > 0)) return false;
    const start = Date.UTC(Number(found[1]), Number(found[2]) - 1, Number(found[3]));
    if (Number.isNaN(start) || new Date(start).getUTCDate() !== Number(found[3])) return false;
    return seconds * 1000 < start - DAY_MS;
  }

  // The library's levels that have a newer version than the one installed.
  function levelsWithUpdates(levels, installed) {
    return (levels || []).filter((level) => installedState(level, installed).state === 'update');
  }

  // What a level's page and card say about it: a word for the status span ("ok" or "warn") and a sentence.
  function installedText(info, steam) {
    const place = steam ? 'in your game' : 'on your headset';
    if (!info || info.state === 'none') return null;
    if (info.state === 'update' && !info.installed) {
      // Known from dates only: nothing is claimed about which version the installed copy is.
      return { word: 'Update available', kind: 'warn', detail: 'A newer version' + (info.available ? ' (' + info.available + ')' : '') + ' was published on '
        + filedText(info.updated) + '; yours was installed before that.' };
    }
    if (info.state === 'update') {
      return { word: 'Update available', kind: 'warn', detail: 'Version ' + info.available + ' is in the library; version ' + info.installed + ' is ' + place + '.' };
    }
    return { word: 'Installed', kind: 'ok', detail: info.installed ? 'Version ' + info.installed + ' is ' + place + '.' : 'It is ' + place + '.' };
  }

  // "1 of your levels has a newer version", "3 of your levels have a newer version".
  function updatesLine(count) {
    return count === 1 ? '1 of your levels has a newer version.' : count + ' of your levels have a newer version.';
  }

  // The remote config's notes, when there are some the person has not closed (`seen` is the id they closed last).
  // The remote config's featured levels, listed first under the default order ("Newest"), in the order the config names
  // them; every other order is left as chosen. A config without them, or another order: the list unchanged.
  function featureFirst(levels, featured, sort) {
    const named = (featured && Array.isArray(featured.levels)) ? featured.levels : [];
    if (sort !== 'newest' || !named.length) return levels;
    const place = (level) => named.indexOf(level.slug);
    const first = levels.filter((level) => place(level) >= 0).sort((a, b) => place(a) - place(b));
    return first.concat(levels.filter((level) => place(level) < 0));
  }

  // The label a featured level's card carries, or '' (not featured, or the config gives no label).
  function featuredLabel(level, featured) {
    if (!featured || !Array.isArray(featured.levels) || !level || !featured.levels.includes(level.slug)) return '';
    return typeof featured.label === 'string' ? featured.label.trim() : '';
  }

  function notesToShow(notes, seen) {
    if (!notes || typeof notes.id !== 'string' || !notes.id || notes.id === seen) return null;
    if (!notes.title && !notes.body) return null;
    return notes;
  }

  // ---------------------------------------------------------------- making a level

  // The text a person pastes into their own coding assistant to start a level. Empty fields stay as placeholders to fill in.
  function starterPrompt(fields) {
    const f = fields || {};
    const fill = (value, placeholder) => (String(value || '').trim() || placeholder);
    return 'Clone ' + fill(f.repository, '<repository URL>') + ' and read CLAUDE.md. '
      + 'Make me a Gunkata level for this song: ' + fill(f.song, '<path or link>') + '. '
      + 'Theme: ' + fill(f.theme, '<describe the world>') + '. '
      + 'Follow the workflow in the repository; my headset is ' + (f.headset ? 'connected' : 'not connected') + '.';
  }

  // ---------------------------------------------------------------- submitting

  // The address of a pull request on GitHub, as core/src/submit.rs `kit_pull_request_problem` accepts it.
  function isPullRequestLink(text) {
    return /^https:\/\/github\.com\/[A-Za-z0-9._-]{1,100}\/[A-Za-z0-9._-]{1,100}\/pull\/[1-9][0-9]{0,8}$/.test(String(text || ''));
  }

  const PROBLEMS = {
    no_source: 'The level does not say where its recording can be found. Paste the link.',
    bad_source: 'The link to the recording is not a usable https address.',
    no_preview: 'No preview pictures could be drawn for this level.',
    no_cover: 'The level has no cover picture.',
    bad_png: 'The cover or a preview picture is damaged or the wrong size.',
    audio_in_level: 'The level file still has audio in it.',
    song_in_level: 'The level file still has its song in it.',
    sequence_data_in_level: 'The level file holds data from the game (enemy movements). It must not.',
    executable_in_level: 'The level file holds a program. Only level files and pictures are accepted.',
    unexpected_entry: 'The level file holds something that is not a level file or a picture.',
    file_too_large: 'A file is larger than the index accepts.',
    folder_too_large: 'The level is larger than the index accepts.',
    zip_too_large: 'The level file is larger than the index accepts.',
    bad_duration: 'The song is shorter than 10 seconds or longer than 20 minutes.',
    manifest_value: 'A name or the description is too long, or a value is out of range.',
    bad_tags: 'Tags must be short words: letters, digits and hyphens.',
    bad_audio_licence: 'Audio can only be included with a reason from the list and a sentence in your own words.',
    undeclared_audio: 'Audio is in the folder without the declaration that you may share it.',
    bad_audio_file: 'The audio must be Ogg Vorbis, Ogg Opus or MP3.',
    audio_too_large: 'The audio is larger than 12 MB.',
    audio_bitrate: 'The audio is over 192 kbit/s.',
    audio_duration: 'The audio is not as long as the level says its song is.',
    inspect_failed: 'The level file has a problem the game would trip over.',
    inspect_unavailable: 'One of the checks could not run on this computer.',
    custom_sequence: 'The level uses an enemy movement that is not one of the game\'s own.',
    metadata_mismatch: 'What the level says about itself does not match its files.',
    requires_mismatch: 'What the level says it needs does not match its files.',
    stock_level: 'This is a stock-game level. The library only takes Gunkata levels: rebuild it without --stock, using something Gunkata adds to the game.',
  };

  // A validator finding in plain words, with the validator's own sentence kept as the detail.
  function problemText(problem) {
    return { text: PROBLEMS[problem.code] || 'The level did not pass a check (' + problem.code + ').', detail: problem.message || '' };
  }

  // The welcome note's paragraphs as text. The tip sentence is part of its paragraph only when there is a tip page.
  // `steam`: the Windows app, where a paragraph's `steam` wording (Quest or Steam) replaces its text.
  function welcomeParagraphs(note, hasTip, steam) {
    return ((note && note.paragraphs) || []).map((paragraph) => (typeof paragraph === 'string' ? paragraph
      : [steam && paragraph.steam ? paragraph.steam : paragraph.text, hasTip ? paragraph.tip : ''].filter(Boolean).join(' ')));
  }

  function splitTags(text) {
    return String(text || '').split(/[,\n]/).map((tag) => tag.trim()).filter(Boolean);
  }

  // The headset to use: the one chosen before if it is still usable, otherwise the first usable Quest with the game.
  function pickHeadset(devices, previous) {
    const usable = devices.filter((device) => device.usable);
    return (usable.find((device) => device.serial === previous)
      || usable.find((device) => device.is_quest && device.game && device.game.installed)
      || usable.find((device) => device.game && device.game.installed)
      || { serial: '' }).serial;
  }

  // Fold a progress event into the list of steps shown to the user.
  function applyProgress(steps, event) {
    const step = steps[event.step - 1];
    if (!step) return steps;
    if (event.state === 'note') {
      step.detail = event.detail;
      step.fraction = typeof event.fraction === 'number' ? event.fraction : null;
    } else {
      step.state = event.state;
      step.fraction = null;
      if (event.detail || event.state !== 'running') step.detail = event.detail;
    }
    return steps;
  }

  function audioSummary(report) {
    const ms = Math.round(Math.abs(report.offset_seconds) * 1000);
    const shift = report.action === 'trim_start' ? 'Your file starts ' + ms + ' ms late; that much will be cut from its start.'
      : report.action === 'pad_start' ? 'Your file starts ' + ms + ' ms early; that much silence will be added.'
      : 'It already lines up with the chart.';
    return 'This is the charted recording (rhythm match ' + report.onset_score.toFixed(2) + ', tone match '
      + report.band_score.toFixed(2) + '). ' + shift;
  }

  // ---------------------------------------------------------------- Gunkata on the player's game

  // Whether a level can be sent to the game as it is on the headset. `status` is the backend's `modkit_status`
  // (null when it is not known: then the backend decides at install time), `requires` the level's kit features.
  //   ready   the game has Gunkata and every feature the level uses
  //   setup   Gunkata is not on the game (never set up, or the game was reinstalled or updated since)
  //   update  the Gunkata on the game is older than the level needs, and this app carries a newer one
  //   app     the level needs features this version of the app does not carry either
  // `missing` lists the features the game lacks, for "update" and "app" only.
  function kitGate(status, requires) {
    if (!status || !status.file) return { state: 'unknown', missing: [] };
    if (status.file.kind !== 'patched') return { state: 'setup', missing: [] };
    const has = status.file.features || [];
    const missing = (requires || []).filter((feature) => !has.includes(feature));
    if (!missing.length) return { state: 'ready', missing };
    const carried = status.kit_features || [];
    return { state: missing.every((feature) => carried.includes(feature)) ? 'update' : 'app', missing };
  }

  // The app carries a kit with features the game on the headset does not have yet.
  function kitUpdateAvailable(status) {
    if (!status || !status.file || status.file.kind !== 'patched') return false;
    if (status.update_available) return true;
    return (status.kit_features || []).some((feature) => !(status.file.features || []).includes(feature));
  }

  // The guided setup: five steps, each "done", "current" (the first one not done) or "todo".
  // `data` is what the backend's `devices` command returned, or null while it is still looking;
  // `modkit` is the backend's `modkit_status` for the headset in use, or null while it is not known.
  function setupSteps(data, supportedVersion, modkit) {
    const devices = (data && data.devices) || [];
    const usable = devices.filter((device) => device.usable);
    const withGame = usable.find((device) => device.game && device.game.installed);
    const waiting = devices.find((device) => !device.usable);
    const version = withGame ? withGame.game.version : '';
    const steps = [
      { id: 'developer', done: devices.length > 0, title: 'Turn on developer mode',
        detail: 'In the Meta Horizon app on your phone: Menu > Devices > your headset > Headset settings > Developer mode. Meta asks you to register as a developer first; it is free. Then restart the headset.',
        link: 'developers.meta.com/horizon/documentation/native/android/mobile-device-setup' },
      { id: 'cable', done: devices.length > 0, title: 'Connect the headset with a USB cable',
        detail: devices.length ? 'Connected: ' + devices.map((device) => device.model || device.serial).join(', ') + '.'
          : 'Use a cable that carries data (many charging cables do not), plugged straight into this computer. Wake the headset.' },
      { id: 'authorise', done: usable.length > 0, title: 'Allow this computer',
        detail: usable.length ? 'This computer is allowed to use USB debugging.'
          : waiting ? waiting.problem + ' ' + waiting.fix
          : 'Put the headset on and choose "Allow" when it asks about USB debugging. Tick "Always allow from this computer".' },
      { id: 'game', done: !!withGame, title: 'Check the game',
        detail: withGame ? 'Pistol Whip ' + version + ' is installed. '
            + (version === supportedVersion ? 'It is the version Gunkata is made for.'
              : 'This app is made for version ' + supportedVersion + '. Shared levels carry no game data: the app reads the enemy movements from your own game, and it can only read version ' + supportedVersion + '. Levels cannot be completed for this version yet, and Gunkata cannot be set up on it.')
          : usable.length ? 'Pistol Whip is not on this headset. Install your copy from the Meta store and start it once.'
          : 'The app checks that Pistol Whip is installed and which version it is.' },
      { id: 'patch', done: !!withGame && !!modkit && !!modkit.file && modkit.file.kind === 'patched', title: 'Set up Gunkata on your game',
        detail: withGame && modkit && modkit.file && modkit.file.kind === 'patched' ? 'Gunkata is on your game. Its levels can be sent to this headset.'
          : 'Adds Gunkata\'s enemies, colours and obstacles to your own copy of the game. Needed once per game version.' },
    ];
    let current = false;
    return steps.map((step) => {
      const state = step.done ? 'done' : current ? 'todo' : 'current';
      if (!step.done) current = true;
      return { id: step.id, title: step.title, detail: step.detail, link: step.link || '', state };
    });
  }

  /** What the install does about the game's enemy sequences, which a shared level names and never carries. */
  function sequencesNote(level, steam) {
    const count = ((level && level.sequences) || []).length;
    if (!count) return 'This level carries nothing of the game\'s.';
    if (steam) {
      return 'This level carries nothing of the game\'s. It names ' + count + ' of the game\'s enemy movement' + (count === 1 ? '' : 's')
        + '; the app reads them from your own Steam copy of Pistol Whip on this PC, the first time only, and keeps just the movements.';
    }
    return 'This level carries nothing of the game\'s. It names ' + count + ' of the game\'s enemy movement'
      + (count === 1 ? '' : 's') + '; the app reads them from your own copy of Pistol Whip, whether or not Gunkata is already on it. '
      + 'The first time, that means copying the game\'s data file (1.6 GB) from the headset to this computer, reading it, and deleting '
      + 'the copy. Only the movements read from it are kept, on this computer, and later installs skip the step.';
  }

  // ---------------------------------------------------------------- where you play: a Quest, or Steam on this PC

  // Which target to use. `saved` is the person's choice ("quest", "steam" or ""). Without one, the one that is there;
  // with both (or neither) there, "" (the window asks with two cards). Off Windows there is only the Quest.
  function chooseTarget(steamSupported, saved, questFound, steamFound) {
    if (!steamSupported) return 'quest';
    if (saved === 'quest' || saved === 'steam') return saved;
    if (questFound && !steamFound) return 'quest';
    if (steamFound && !questFound) return 'steam';
    return '';
  }

  // The Steam status (core/src/steam.rs, Status) in the shape `kitGate` reads, so a level asks the same of either game.
  function steamGate(steam) {
    if (!steam || !steam.state) return null;
    const patched = steam.state === 'set_up' || steam.state === 'update_available';
    return { file: { kind: patched ? 'patched' : steam.state === 'not_set_up' || steam.state === 'restored_by_steam' ? 'stock' : 'unknown', features: steam.features || [] },
      kit_features: steam.kit_features || [] };
  }

  // Steam states in which the game can be used at all: anything else is said, with what to do, and blocks installs.
  const STEAM_REFUSED = ['not_found', 'not_eligible', 'steam_busy', 'wrong_version', 'unknown', 'files_missing'];

  // The Steam setup: three steps, each "done", "current" or "todo".
  function steamSetupSteps(steam) {
    const found = !!(steam && steam.found);
    const usable = found && !STEAM_REFUSED.includes(steam.state);
    const ready = usable && (steam.state === 'set_up' || steam.state === 'update_available');
    const steps = [
      { id: 'steam-find', done: found, title: 'Find Pistol Whip in Steam',
        detail: found ? 'Found in your Steam library' + (steam.chosen ? ' (the folder you chose).' : '.') : steam ? steam.message + ' ' + steam.hint : 'Looking in your Steam libraries…' },
      { id: 'steam-check', done: usable, title: 'Check the game',
        detail: usable ? 'Pistol Whip ' + (steam.game_version || '') + ', installed by Steam. It is the version Gunkata is made for.'
          : found ? steam.message + ' ' + steam.hint : 'The app checks that Steam installed it and which version it is.' },
      { id: 'steam-patch', done: ready && steam.state === 'set_up', title: 'Set up Gunkata on your game',
        detail: ready ? (steam.state === 'set_up' ? 'Gunkata is on your game. Install levels from the Library.' : steam.message)
          : 'Adds Gunkata\'s enemies, colours and obstacles to your own copy of the game, on this PC. Needed once per game version.' },
    ];
    let current = false;
    return steps.map((step) => {
      const state = step.done ? 'done' : current ? 'todo' : 'current';
      if (!step.done) current = true;
      return { id: step.id, title: step.title, detail: step.detail, link: '', state };
    });
  }

  // ---------------------------------------------------------------- the Maintainer page: submissions on GitHub

  // The groups of the queue, in the order the page shows them. "replace" sits with the ready ones: it passes, and
  // only the maintainer's decision is missing.
  const REVIEW_GROUPS = [
    { id: 'ready', title: 'Ready to play', groups: ['ready', 'replace'] },
    { id: 'waiting', title: 'Being checked', groups: ['waiting'] },
    { id: 'fixes', title: 'Needs fixes', groups: ['fixes'] },
  ];

  function reviewGroups(items) {
    return REVIEW_GROUPS.map((group) => Object.assign({}, group, { items: (items || []).filter((item) => group.groups.includes(item.group)) }));
  }

  // "30 Nov 2026" from GitHub's time, in UTC so a test reads the same anywhere.
  function filedText(iso) {
    const found = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || '');
    if (!found) return '';
    const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
    return Number(found[3]) + ' ' + (months[Number(found[2]) - 1] || '') + ' ' + found[1];
  }

  // New level, an update of the submitter's own, or one that replaces someone else's: from the intake comment.
  function reviewKind(item) {
    const facts = (item && item.facts) || {};
    if (item && item.group === 'replace' || facts.kind === 'other update') {
      return 'Replaces a level submitted by someone else' + (facts.whose ? ' (' + facts.whose + ')' : '') + (facts.replaces ? ': ' + facts.replaces : '');
    }
    if (facts.kind === 'own update') return 'An update of their own level' + (facts.replaces ? ', ' + facts.replaces : '');
    if (facts.kind === 'update') return 'An update' + (facts.replaces ? ' of ' + facts.replaces : '');
    if (facts.kind === 'new') return 'A new level';
    return '';
  }

  // The short facts of a submission: from the fetched file when it is on this computer (the same rule as the
  // library's cards), else from the intake comment (which gives no enemy count, so no intensity word yet).
  function reviewFacts(item) {
    const facts = (item && item.facts) || {};
    const level = item && item.fetched && item.fetched.level;
    const parts = [];
    const seconds = level ? level.duration_seconds : facts.length_seconds;
    if (seconds) parts.push(clock(seconds));
    if (level && level.workout) parts.push(...workoutCard(level));
    else if (typeof facts.squats_per_minute === 'number') parts.push(one(facts.squats_per_minute) + ' squats a minute');
    const packs = level ? ownPacks(level).length > 0 : facts.brings_pack;
    if (packs === true) parts.push('Brings its own enemies');
    const kind = reviewKind(item);
    if (kind) parts.push(kind);
    return parts;
  }

  // The marker's sha256 of a submission, or ''.
  function reviewSha(item) {
    return (item && item.marker && item.marker.sha256) || '';
  }

  // This exact file was installed as a test level in this session (the backend's record).
  function reviewTested(item, session) {
    const sha = reviewSha(item);
    return !!sha && ((session && session.tested) || []).some((entry) => entry.issue === item.issue && entry.sha256 === sha);
  }

  // Why Accept is off for a submission, in words; '' when it is on. Mirrors core/src/intake.rs, `accept_blocked`,
  // which decides again before anything is posted.
  function acceptBlocked(item, session) {
    if (!item || (item.group !== 'ready' && item.group !== 'replace')) return 'It has not passed the automatic check.';
    if (!reviewTested(item, session)) return 'Install it as a test level and play it first: Accept is offered only for the exact file you installed in this session.';
    const pending = session && session.pending;
    if (pending) return 'Waiting for the library’s reply to “' + pending.line + '” on #' + pending.issue + '. GitHub keeps only one waiting command, so the next one waits for that reply.';
    return '';
  }

  // How the page can post: "gh" (the agreed GitHub CLI, with write access), or "copy" (the person pastes the line).
  function reviewPoster(session) {
    const account = session && session.account;
    return account && account.can_write ? 'gh' : 'copy';
  }

  // ---------------------------------------------------------------- My levels: levels the person built and added to the app

  // The steps an "install_mine" job shows before the backend names them (core/src/mine.rs, `steps`).
  const MINE_STAGES = ['Reading your level', 'Checking the headset', 'Sending to headset', 'Verifying'];
  const MINE_STEAM_STAGES = ['Reading your level', 'Checking your game', 'Adding it to Pistol Whip', 'Verifying'];

  // Where the app keeps what it installed of a level: a headset by its serial, or Steam on this PC.
  function minePlace(steam, serial) {
    return steam ? 'steam-pc' : serial || '';
  }

  const sameName = (a, b) => String(a || '').toLowerCase() === String(b || '').toLowerCase() && !!a;

  // The copies of a level of one's own on the game in use: its ZIP waiting in the import folder, or the folder the
  // game imported it into. Names are compared ignoring case, as the backend does.
  function mineCopies(entry, installed) {
    return (installed || []).filter((item) => (item.location === 'zip' && sameName(item.name, entry.remote_zip))
      || (item.location === 'mix' && sameName(item.name, entry.remote_folder)));
  }

  // A level of one's own on the game in use:
  //   unknown  there is no list to look in (no headset, no game found, or not read yet)
  //   none     not there
  //   current  there, and it is the build the app holds now
  //   newer    there, but the app holds a newer build than the one installed (or does not know which build it is)
  function mineState(entry, installed, place) {
    if (!entry || !Array.isArray(installed)) return 'unknown';
    if (!mineCopies(entry, installed).length) return 'none';
    const record = place && entry.installs && entry.installs[place];
    return record && record.sha256 && record.sha256 === entry.sha256 ? 'current' : 'newer';
  }

  // The words for that state: a short word for the status span and its kind, with a sentence.
  function mineStateText(stateName, steam) {
    const where = steam ? 'in your game' : 'on your headset';
    if (stateName === 'current') return { word: 'Installed', kind: 'ok', detail: 'This build is ' + where + '.' };
    if (stateName === 'newer') return { word: 'Installed: a newer build is ready', kind: 'warn', detail: 'An older build is ' + where + '. Install again to put this one there.' };
    if (stateName === 'none') return { word: 'Not installed', kind: '', detail: steam ? 'It is not in your game yet.' : 'It is not on your headset yet.' };
    return { word: steam ? 'No game to check' : 'No headset to check', kind: '',
      detail: steam ? 'Pistol Whip on Steam was not found on this PC, so the app cannot tell whether the level is in it.' : 'No headset is connected, so the app cannot tell whether the level is on it.' };
  }

  // Which buttons an entry shows, and the label of the one that installs.
  function mineActions(entry, stateName, steam) {
    const there = stateName === 'current' || stateName === 'newer';
    return {
      install: stateName === 'newer' ? 'Install the newer build' : there ? 'Reinstall' : 'Install',
      replace: there,                                     // the copy there is replaced (replace_existing)
      remove: there ? (steam ? 'Remove from game' : 'Remove from headset') : '',
      submit: !!entry && entry.kind === 'gunkata',
    };
  }

  // "Gunkata level" or "Stock-game level", and the one plain line on what that means.
  function mineKind(entry) {
    if (entry && entry.kind === 'stock') return { label: 'Stock-game level', line: 'It plays on the unmodified game: Gunkata does not need to be set up for it.' };
    return { label: 'Gunkata level', line: 'It needs Gunkata set up on your game (Setup page).' };
  }

  function dayText(seconds) {
    return typeof seconds === 'number' && seconds > 0 ? new Date(seconds * 1000).toISOString().slice(0, 10) : '';
  }

  // "Added 2026-12-09", or "Added 2026-12-01 · Updated 2026-12-09 (build 3)" once it has been replaced.
  function mineDates(entry) {
    const added = dayText(entry && entry.added);
    const parts = added ? ['Added ' + added] : [];
    if (entry && entry.revision > 1) parts.push(['Updated', dayText(entry.updated), '(build ' + entry.revision + ')'].filter(Boolean).join(' '));
    return parts.join(' · ');
  }

  // What "Add a level I built" says when the backend has taken the file.
  function addOutcomeText(outcome, title) {
    if (outcome === 'updated') return { word: 'Updated', line: 'Updated: this replaces the build you added before.' };
    if (outcome === 'same') return { word: 'Already here', line: 'This exact build is already in My levels.' };
    return { word: 'Added', line: 'Added' + (title ? ': ' + title : '') + '.' };
  }

  // What an import from the hand-off folder (at launch or when the window comes back) says: one line per level
  // added or replaced. The same build again says nothing.
  // Each is { id, outcome, text }. A level that was replaced says so plainly: its earlier build is kept (and can be
  // restored), and nothing on the headset or in the game was touched by the import.
  function importAnnouncements(imported) {
    return (imported || []).filter((item) => item && (item.outcome === 'added' || item.outcome === 'updated'))
      .map((item) => ({ id: item.id || '', outcome: item.outcome, text: item.outcome === 'added' ? 'Added from your assistant: ' + (item.title || 'a level')
        : 'Updated from the hand-off folder: ' + (item.title || 'a level') + '. The build you had before is kept.' }));
  }

  // Said after an import replaced a level that is on the game in use ("current" or "newer"): the import changed nothing there.
  function untouchedLine(stateName, steam) {
    if (stateName !== 'current' && stateName !== 'newer') return '';
    return steam ? 'Nothing in your game changed.' : 'Nothing on your headset changed.';
  }

  // On an entry that keeps the build it had before it was replaced: when and how it was replaced, and that the old one is kept.
  function previousLine(entry) {
    if (!entry || !entry.has_previous) return '';
    const day = dayText(entry.updated);
    const when = day ? ' ' + day : '';
    const how = entry.updated_from === 'inbox' ? 'Updated' + when + ' from the hand-off folder (your assistant or a terminal).'
      : entry.updated_from === 'button' ? 'Updated' + when + ': you added a newer build.'
      : 'Updated' + when + '.';
    return how + ' The build from before is kept.';
  }

  // What "Restore previous build" says when it has worked.
  function restoredText(title) {
    return 'Restored the previous build of ' + (title || 'the level') + '. The newer one is kept: press Restore previous build again to go back to it.';
  }

  // Whether to read My levels again. Never while a read is on its way; when the window comes back (`focus`), not
  // within `gap` milliseconds of the last read, so switching windows to and fro does not ask the backend each time.
  const MINE_FOCUS_GAP = 4000;
  function mineRefreshDue(reason, now, last, inFlight, gap) {
    if (inFlight) return false;
    if (reason !== 'focus') return true;
    return !(typeof last === 'number' && last > 0) || now - last >= (gap == null ? MINE_FOCUS_GAP : gap);
  }

  const api = { MINE_STAGES, MINE_STEAM_STAGES, MINE_FOCUS_GAP, minePlace, mineCopies, mineState, mineStateText, mineActions, mineKind, mineDates, addOutcomeText,
    importAnnouncements, untouchedLine, previousLine, restoredText, mineRefreshDue, chooseTarget, steamGate, steamSetupSteps, STEAM_REFUSED, STEAM_STAGES, REBUILD_TIME_STEAM, ownPacks, levelNeeds, packLine, sizeText, REBUILD_QUESTION, REBUILD_TIME, clock, featureName, kitGate, kitUpdateAvailable, filterLevels, songLine, pickHeadset, applyProgress, audioSummary, setupSteps, sequencesNote,
    searchText, facets, SORTS, sortLevels, HARD_LEVELS, INTENSITIES, INTENSITY_RULE, MOVES_SPLIT, enemiesPerMinute, movesPerMinute, intensity,
    intensityName, intensityReason, workoutCard, workoutFacts, windowRows, posterGrid, ratingText, fileSize, songDecision, songFailure, sendProgress, splitLines, recordingLine, sourceLinks,
    SEND_STAGES, SAVE_STAGES, jobTitle, plannedSteps, originalNote, olderCopies, starterPrompt,
    isPullRequestLink, problemText, splitTags, welcomeParagraphs,
    versionParts, compareVersions, installedState, arrivedBefore, levelsWithUpdates, installedText, updatesLine, notesToShow, featureFirst, featuredLabel,
    REVIEW_GROUPS, reviewGroups, filedText, reviewKind, reviewFacts, reviewSha, reviewTested, acceptBlocked, reviewPoster };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.View = api;
})(typeof window !== 'undefined' ? window : globalThis);
