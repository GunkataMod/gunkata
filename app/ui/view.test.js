const test = require('node:test');
const assert = require('node:assert');
const View = require('./view.js');

test('durations read as minutes and seconds', () => {
  assert.equal(View.clock(235.0093), '3:55');
  assert.equal(View.clock(59.6), '1:00');
  assert.equal(View.clock(undefined), '0:00');
});

test('the library has no filter for what a level needs of the game: every level is a Gunkata level', () => {
  const levels = [{ slug: 'a', requires: ['materials:Paint'], tags: ['neon'] }, { slug: 'b', requires: ['obstacleSet:Hidden'], tags: [] }];
  assert.deepEqual(View.filterLevels(levels, {}).map((l) => l.slug), ['a', 'b']);
  assert.deepEqual(View.filterLevels(levels, { kit: 'stock' }).map((l) => l.slug), ['a', 'b'], 'an old "kit" filter means nothing');
  assert.deepEqual(View.filterLevels(levels, { tag: 'neon' }).map((l) => l.slug), ['a']);
});

test('a level is held back only by what the game on the headset lacks', () => {
  const kit = ['obstacleSet:Hidden', 'materials:Flat', 'materials:Paint', 'enemySet:Marines'];
  const status = (kind, features, carried) => ({ file: { kind, features }, kit_features: carried || kit });
  const level = ['obstacleSet:Hidden', 'enemySet:Marines'];
  assert.deepEqual(View.kitGate(null, level), { state: 'unknown', missing: [] });
  assert.equal(View.kitGate(status('stock', []), level).state, 'setup');
  assert.equal(View.kitGate(status('unknown', []), level).state, 'setup');
  assert.equal(View.kitGate(status('stock', []), []).state, 'setup', 'the app sends nothing to a game without Gunkata');
  assert.deepEqual(View.kitGate(status('patched', kit), level), { state: 'ready', missing: [] });
  // An older kit on the game: exactly what is missing, and whether this app can add it.
  assert.deepEqual(View.kitGate(status('patched', ['obstacleSet:Hidden', 'materials:Flat']), level), { state: 'update', missing: ['enemySet:Marines'] });
  assert.deepEqual(View.kitGate(status('patched', kit), ['enemySet:Wraiths']), { state: 'app', missing: ['enemySet:Wraiths'] });
  assert.equal(View.kitUpdateAvailable(status('patched', ['obstacleSet:Hidden'])), true);
  assert.equal(View.kitUpdateAvailable(status('patched', kit)), false);
  assert.equal(View.kitUpdateAvailable(status('stock', [])), false);
  assert.equal(View.kitUpdateAvailable(null), false);
});

test('the headset choice survives a refresh and prefers a Quest with the game', () => {
  const phone = { serial: 'P', usable: true, is_quest: false, game: { installed: false } };
  const quest = { serial: 'Q', usable: true, is_quest: true, game: { installed: true } };
  const locked = { serial: 'L', usable: false, is_quest: true, game: null };
  assert.equal(View.pickHeadset([phone, quest, locked], ''), 'Q');
  assert.equal(View.pickHeadset([phone, quest], 'P'), 'P');
  assert.equal(View.pickHeadset([phone, quest], 'L'), 'Q');
  assert.equal(View.pickHeadset([locked], 'L'), '');
  assert.equal(View.pickHeadset([phone], ''), '');
});

test('progress events update the right step and keep notes under it', () => {
  const steps = [{ label: 'one', state: '', detail: '' }, { label: 'two', state: '', detail: '' }];
  View.applyProgress(steps, { step: 1, state: 'running', detail: '' });
  View.applyProgress(steps, { step: 1, state: 'note', detail: 'Encoding' });
  assert.deepEqual(steps[0], { label: 'one', state: 'running', detail: 'Encoding', fraction: null });
  View.applyProgress(steps, { step: 1, state: 'note', detail: '1.0 MB of 4.0 MB', fraction: 0.25 });
  assert.equal(steps[0].fraction, 0.25);
  View.applyProgress(steps, { step: 1, state: 'done', detail: 'Built.' });
  View.applyProgress(steps, { step: 2, state: 'failed', detail: 'Cancelled.' });
  assert.deepEqual(steps.map((s) => s.state), ['done', 'failed']);
  View.applyProgress(steps, { step: 9, state: 'done', detail: '' });
});

test('the audio report is put in words', () => {
  const late = View.audioSummary({ offset_seconds: 0.37, action: 'trim_start', onset_score: 0.989, band_score: 1 });
  assert.match(late, /370 ms late/);
  assert.match(View.audioSummary({ offset_seconds: -0.25, action: 'pad_start', onset_score: 1, band_score: 1 }), /250 ms early/);
  assert.match(View.audioSummary({ offset_seconds: 0.0001, action: 'none', onset_score: 1, band_score: 1 }), /already lines up/);
  assert.equal(View.featureName('enemySet:Marines'), 'Marine enemies');
  assert.equal(View.songLine({ song: { artist: 'Justice', title: 'Genesis' } }), 'Justice – Genesis');
});

test('the setup guide walks from nothing connected to a checked game', () => {
  const states = (data, modkit) => View.setupSteps(data, '1.6.0.2', modkit).map((step) => step.state);
  assert.deepEqual(states(null), ['current', 'todo', 'todo', 'todo', 'todo']);
  assert.deepEqual(states({ devices: [] }), ['current', 'todo', 'todo', 'todo', 'todo']);
  const waiting = { devices: [{ serial: 'Q', usable: false, state: 'unauthorized', problem: 'Not yet allowed.', fix: 'Choose Allow.' }] };
  assert.deepEqual(states(waiting), ['done', 'done', 'current', 'todo', 'todo']);
  assert.match(View.setupSteps(waiting, '1.6.0.2')[2].detail, /Choose Allow/);
  const noGame = { devices: [{ serial: 'Q', model: 'Quest 3', usable: true, game: { installed: false } }] };
  assert.deepEqual(states(noGame), ['done', 'done', 'done', 'current', 'todo']);
  assert.match(View.setupSteps(noGame, '1.6.0.2')[3].detail, /not on this headset/);
  const ready = { devices: [{ serial: 'Q', model: 'Quest 3', usable: true, game: { installed: true, version: '1.6.0.2' } }] };
  // The last step is Gunkata on the game: not done until the game file on the headset is a patched one.
  assert.deepEqual(states(ready), ['done', 'done', 'done', 'done', 'current']);
  assert.deepEqual(states(ready, { file: { kind: 'stock', features: [] } }), ['done', 'done', 'done', 'done', 'current']);
  assert.deepEqual(states(ready, { file: { kind: 'patched', features: [] } }), ['done', 'done', 'done', 'done', 'done']);
  assert.equal(View.setupSteps(ready, '1.6.0.2')[4].title, 'Set up Gunkata on your game');
  assert.match(View.setupSteps(ready, '1.6.0.2')[3].detail, /the version Gunkata is made for/);
  const newer = { devices: [{ serial: 'Q', usable: true, game: { installed: true, version: '1.7.0' } }] };
  assert.deepEqual(states(newer), ['done', 'done', 'done', 'done', 'current']);
  assert.match(View.setupSteps(newer, '1.6.0.2')[3].detail, /made for version 1\.6\.0\.2.*cannot be completed.*cannot be set up/);
  // The developer-mode step is words only: an address to read, never a link the app opens.
  assert.match(View.setupSteps(null, '1.6.0.2')[0].link, /^developers\.meta\.com/);
});

test('the install page says where the enemy movements come from', () => {
  const note = View.sequencesNote({ sequences: ['__DefaultEnemySequence', 'BeatSpawn_Stationary'] });
  assert.match(note, /nothing of the game's/);
  assert.match(note, /names 2 of the game's enemy movements/);
  assert.match(note, /your own copy of Pistol Whip/);
  assert.match(note, /1\.6 GB.*deleting the copy/);
  assert.doesNotMatch(View.sequencesNote({ sequences: [] }), /1\.6 GB/);
  assert.doesNotMatch(View.sequencesNote({}), /1\.6 GB/);
});

test('a job has a name, its stages before the backend answers, and a bar that is exact when a size is known', () => {
  assert.equal(View.jobTitle('install', { level: { title: 'A - B' } }), 'Sending “A - B” to the headset');
  assert.equal(View.jobTitle('install', { level: { title: 'A - B' } }, true), 'Saving “A - B” as a ZIP');
  assert.equal(View.jobTitle('helper_install'), 'Installing the song helper');
  assert.deepEqual(View.SEND_STAGES.slice(3), ['Getting the song', 'Checking it is the right recording', 'Building the level', 'Sending to headset', 'Verifying']);
  const planned = View.plannedSteps('install', false);
  assert.deepEqual(planned.map((step) => step.state), ['running', '', '', '', '', '', '', '']);
  assert.equal(View.plannedSteps('install', true).length, View.SAVE_STAGES.length);
  assert.deepEqual(View.plannedSteps('patch'), []);
  assert.deepEqual(View.sendProgress(planned), { percent: 6, label: 'Getting the level', detail: '', determinate: false, state: 'running' });
  const steps = [{ label: 'a', state: 'done' }, { label: 'b', state: 'running', detail: '0.40 GB of 1.60 GB', fraction: 0.25 }, { label: 'c', state: '' }, { label: 'd', state: '' }];
  assert.deepEqual(View.sendProgress(steps), { percent: 31, label: 'b', detail: '0.40 GB of 1.60 GB', determinate: true, state: 'running' });
  assert.equal(View.sendProgress([]).label, 'Starting');
  assert.equal(View.sendProgress(steps.map((step) => Object.assign({}, step, { state: 'done' }))).state, 'done');
});

test('the note about the original game file ends in something to do, whatever is on the headset and on this computer', () => {
  const status = (kind, backup) => ({ file: { kind }, backup_present: backup, backup_path: '/data/modkit/backup/x.obb' });
  const here = View.originalNote(status('patched', true));
  assert.deepEqual([here.restore, here.rebuild, here.elsewhere], [true, true, false]);
  const fresh = View.originalNote(status('stock', false));
  assert.deepEqual([fresh.restore, fresh.rebuild], [false, true]);
  assert.match(fresh.lines.join(' '), /not made yet\. It is saved to \/data\/modkit\/backup\/x\.obb when Gunkata is set up/);
  const elsewhere = View.originalNote(status('patched', false));
  assert.deepEqual([elsewhere.restore, elsewhere.rebuild, elsewhere.elsewhere], [false, false, true]);
  assert.match(elsewhere.lines.join(' '), /not available on this computer, because the original game file was not backed up here/);
  assert.match(elsewhere.lines.join(' '), /on the computer that set Gunkata up.*install it again from the store/);
  const unknown = View.originalNote(status('unknown', false));
  assert.match(unknown.lines[unknown.lines.length - 1], /install it again from the store.*press “Check again”/);
  assert.deepEqual(View.originalNote(null).lines, []);
});

test('older copies of a level are counted under its newest copy, once', () => {
  const level = (name, stem, older) => ({ name, stem, older });
  const rows = View.olderCopies([level('Title', 'a', true), level('Gunkata-a', 'a', false), level('Gunkata-a.zip', 'a', false), level('WhipFit-a-v2', 'a', true), level('Other', 'b', false)]);
  assert.deepEqual(rows.map((row) => [row.level.name, row.older, row.tidy]),
    [['Title', true, 0], ['Gunkata-a', false, 2], ['Gunkata-a.zip', false, 0], ['WhipFit-a-v2', true, 0], ['Other', false, 0]]);
});

test('the starter prompt carries the repository, the song, the theme and whether the headset is connected', () => {
  assert.equal(View.starterPrompt({ repository: 'https://github.com/o/gunkata', song: ' ~/a.mp3 ', theme: 'a hotel at night', headset: false }),
    'Clone https://github.com/o/gunkata and read CLAUDE.md. Make me a Gunkata level for this song: ~/a.mp3. Theme: a hotel at night. '
    + 'Follow the workflow in the repository; my headset is not connected.');
  assert.match(View.starterPrompt({}), /Clone <repository URL> .*song: <path or link>\. Theme: <describe the world>\./);
});

// The four levels of the public library as their manifests describe them (length, enemies, workout summary).
const LIBRARY = [
  { slug: 'derezzed', duration_seconds: 105.048, counts: { enemies: { Normal: 96 } }, workout: { squats_per_minute: 7.4, leans_per_minute: 20.6, strikes_per_minute: 17.1, intensity: 52.5 } },
  { slug: 'emperor', duration_seconds: 259.7387, counts: { enemies: { Normal: 312 } }, workout: { squats_per_minute: 3.0, leans_per_minute: 7.6, strikes_per_minute: 23.6, intensity: 37.2 } },
  { slug: 'genesis', duration_seconds: 235.0093, counts: { enemies: { Normal: 244 } }, workout: { squats_per_minute: 1.5, leans_per_minute: 5.9, strikes_per_minute: 21.4, intensity: 30.3 } },
  { slug: 'halo', duration_seconds: 231.54, counts: { enemies: { Normal: 260 } }, workout: { squats_per_minute: 4.1, leans_per_minute: 13.7, strikes_per_minute: 22.8, intensity: 44.7 } },
];

test('the intensity bands are the game\'s own Hard levels, as the repository keeps them for flow_metrics.py', () => {
  const fs = require('node:fs');
  const path = require('node:path');
  const reference = JSON.parse(fs.readFileSync(path.join(__dirname, '..', '..', 'tools', 'official_study', 'flow_reference.json'), 'utf8'));
  assert.deepEqual(View.HARD_LEVELS, { enemies: reference.metrics['enemies/min'], moves: reference.metrics['body moves/min'] });
  assert.equal(View.MOVES_SPLIT, reference.metrics['body moves/min'][1]);
});

test('each level gets an intensity word by the stated rule, and a level without numbers gets none', () => {
  assert.deepEqual(LIBRARY.map((level) => [level.slug, View.intensity(level)]),
    [['derezzed', 'high'], ['emperor', 'moderate'], ['genesis', 'light'], ['halo', 'high']]);
  assert.deepEqual(LIBRARY.map((level) => View.enemiesPerMinute(level).toFixed(1)), ['54.8', '72.1', '62.3', '67.4']);
  assert.deepEqual(LIBRARY.map((level) => View.movesPerMinute(level).toFixed(1)), ['28.0', '10.6', '7.4', '17.8']);
  // The edges: at the 90th percentile of either is high; above both medians is high; below both is light.
  const at = (enemiesPerMinute, moves) => View.intensity({ duration_seconds: 60, counts: { enemies: { Hard: enemiesPerMinute } },
    workout: { squats_per_minute: moves, leans_per_minute: 0, strikes_per_minute: 0 } });
  assert.equal(at(80, 0), 'high');
  assert.equal(at(0, 25.42), 'high');
  assert.equal(at(65, 11.4), 'high');
  assert.equal(at(65, 11), 'moderate');
  assert.equal(at(64, 11), 'light');
  // Several difficulties: the largest chart counts.
  assert.equal(View.enemiesPerMinute({ duration_seconds: 60, counts: { enemies: { Easy: 10, Hard: 70 } } }), 70);
  for (const missing of [{ duration_seconds: 60 }, { duration_seconds: 60, workout: LIBRARY[0].workout }, { duration_seconds: 0, counts: { enemies: { Normal: 5 } }, workout: LIBRARY[0].workout }]) {
    assert.equal(View.intensity(missing), null);
  }
  assert.deepEqual(View.workoutCard({ duration_seconds: 60 }), []);
});

test('the workout is said in plain words, with the reason for the word', () => {
  assert.deepEqual(View.workoutCard(LIBRARY[0]), ['High intensity', '7.4 squats a minute']);
  assert.deepEqual(View.workoutFacts(LIBRARY[0]), [['Length', '1:45'],
    ['Intensity', 'High. More squats and leans than nine in ten of Pistol Whip’s own Hard levels.'],
    ['Enemies', '54.8 a minute (96 in all)'], ['Squats', '7.4 a minute: bars to duck under'], ['Leans', '20.6 a minute: pillars to lean past'],
    ['Strikes', '17.1 a minute: shield guards to hit by hand']]);
  assert.deepEqual(LIBRARY.map((level) => View.intensityReason(level)), [
    'More squats and leans than nine in ten of Pistol Whip’s own Hard levels.',
    'More enemies than a typical Hard level of Pistol Whip itself, but fewer squats and leans.',
    'Fewer enemies, and fewer squats and leans, than a typical Hard level of Pistol Whip itself.',
    'More enemies, and more squats and leans, than a typical Hard level of Pistol Whip itself.']);
  assert.doesNotMatch(JSON.stringify(LIBRARY.map(View.workoutFacts)) + View.INTENSITY_RULE, /density|per minute|\/min|BPM/i);
});

test('the list filters by intensity and by squats and leans, and sorts by them; a level without numbers lists last', () => {
  const old = { slug: 'old', duration_seconds: 100, counts: { enemies: { Normal: 50 } } };
  const all = LIBRARY.concat([old]);
  const slugs = (levels) => levels.map((level) => level.slug);
  assert.deepEqual(slugs(View.filterLevels(all, {})), ['derezzed', 'emperor', 'genesis', 'halo', 'old']);
  assert.deepEqual(slugs(View.filterLevels(all, { intensity: 'high' })), ['derezzed', 'halo']);
  assert.deepEqual(slugs(View.filterLevels(all, { intensity: 'light' })), ['genesis']);
  assert.deepEqual(slugs(View.filterLevels(all, { moves: 'many' })), ['derezzed', 'halo']);
  assert.deepEqual(slugs(View.filterLevels(all, { moves: 'few' })), ['emperor', 'genesis']);
  assert.deepEqual(slugs(View.filterLevels(all, { maxSeconds: 120 })), ['derezzed', 'old']);
  assert.deepEqual(slugs(View.sortLevels(all, 'intensity')), ['derezzed', 'halo', 'emperor', 'genesis', 'old']);
  assert.deepEqual(slugs(View.sortLevels(all, 'gentlest')), ['genesis', 'emperor', 'halo', 'derezzed', 'old']);
  assert.deepEqual(slugs(View.sortLevels(all, 'squats')), ['derezzed', 'halo', 'emperor', 'genesis', 'old']);
  assert.deepEqual(slugs(View.sortLevels(all, 'leans')), ['derezzed', 'halo', 'emperor', 'genesis', 'old']);
  assert.deepEqual(slugs(View.sortLevels(all, 'length')), ['old', 'derezzed', 'halo', 'genesis', 'emperor']);
  assert.deepEqual(slugs(View.sortLevels(all, 'longest')), ['emperor', 'genesis', 'halo', 'derezzed', 'old']);
});

test('the Maintainer page: groups, facts, and when Accept is offered', () => {
  const sha = 'a'.repeat(64);
  const item = (issue, group, extra) => Object.assign({ issue, group, marker: { sha256: sha, ok: true, replace: group === 'replace' },
    facts: { length_seconds: 125, squats_per_minute: 3.25, brings_pack: false, kind: 'new', whose: '', replaces: '' }, fetched: null }, extra || {});
  const groups = View.reviewGroups([item(1, 'fixes'), item(2, 'ready'), item(3, 'waiting'), item(4, 'replace')]);
  assert.deepEqual(groups.map((group) => [group.id, group.items.map((entry) => entry.issue)]), [['ready', [2, 4]], ['waiting', [3]], ['fixes', [1]]]);
  assert.equal(View.filedText('2026-11-30T19:48:46Z'), '30 Nov 2026');
  assert.equal(View.filedText('nonsense'), '');
  assert.deepEqual(View.reviewFacts(item(2, 'ready')), ['2:05', '3.3 squats a minute', 'A new level']);
  // Once fetched, the level's own numbers and the library's intensity word.
  const level = { duration_seconds: 180, counts: { enemies: { Hard: 300 } }, workout: { squats_per_minute: 2, leans_per_minute: 30, strikes_per_minute: 1 }, packs: [{ id: 'x', builtin: false }] };
  assert.deepEqual(View.reviewFacts(item(2, 'ready', { fetched: { level } })), ['3:00', 'High intensity', '2.0 squats a minute', 'Brings its own enemies', 'A new level']);
  assert.equal(View.reviewKind(item(4, 'replace', { facts: { kind: 'other update', whose: 'alice', replaces: 'Old' } })), 'Replaces a level submitted by someone else (alice): Old');
  // Accept: only a passing submission, only after this exact file was installed, and not while a command waits.
  assert.match(View.acceptBlocked(item(1, 'fixes'), {}), /has not passed/);
  assert.match(View.acceptBlocked(item(2, 'ready'), { tested: [{ issue: 2, sha256: 'b'.repeat(64) }] }), /^Install it as a test level/);
  assert.match(View.acceptBlocked(item(2, 'ready'), { tested: [{ issue: 3, sha256: sha }] }), /^Install it as a test level/);
  assert.equal(View.acceptBlocked(item(2, 'ready'), { tested: [{ issue: 2, sha256: sha }] }), '');
  assert.match(View.acceptBlocked(item(2, 'ready'), { tested: [{ issue: 2, sha256: sha }], pending: { issue: 9, line: '/accept x' } }), /one waiting command/);
  assert.equal(View.reviewPoster({ account: { login: 'm', can_write: true } }), 'gh');
  assert.equal(View.reviewPoster({ account: { login: 'm', can_write: false } }), 'copy');
  assert.equal(View.reviewPoster({}), 'copy');
});

test('the wall of posters: as many columns as fit, cards 9:16 with their lines, whole pixels', () => {
  const wide = View.posterGrid(1000, 168, 16, 114);
  assert.equal(wide.columns, 5);
  assert.equal(wide.cardHeight, Math.round(((1000 - 64) / 5) * 16 / 9) + 114);
  assert.equal(wide.rowHeight, wide.cardHeight + 16);
  assert.equal(View.posterGrid(600, 168, 16, 114).columns, 3);
  assert.equal(View.posterGrid(100, 168, 16, 114).columns, 1, 'one column, however narrow');
  assert.ok(Number.isInteger(View.posterGrid(777, 168, 16, 114).rowHeight));
});

test('the recording a level needs, its links in the order they are tried, and lines from a text box', () => {
  const level = { song: { title: 'Song', artist: 'Band' }, duration_seconds: 285.4, release: ' Album version ',
    source: { kind: 'link', url: 'https://example.org/a' },
    backup_sources: [{ kind: 'link', url: 'https://example.org/b' }, { kind: 'link', url: 'https://example.org/a' }, { kind: 'link', url: 'http://example.org/c' }] };
  assert.equal(View.recordingLine(level), 'Band – Song, 4:45 long (Album version)');
  assert.equal(View.recordingLine({ song: {}, duration_seconds: 0 }), 'the song');
  assert.deepEqual(View.sourceLinks(level), ['https://example.org/a', 'https://example.org/b']);
  assert.deepEqual(View.sourceLinks({ source: null }), []);
  assert.deepEqual(View.splitLines(' a \r\n\n b\n'), ['a', 'b']);
  assert.deepEqual(View.splitLines(undefined), []);
});

test('versions compare number by number, and text that is not a version says nothing', () => {
  assert.equal(View.compareVersions('1.10.0', '1.9.0'), 1);
  assert.equal(View.compareVersions('1.0.0', '1.0.1'), -1);
  assert.equal(View.compareVersions('1.2', '1.2.0'), 0);
  assert.equal(View.compareVersions(' 2.0.0 ', 'v2.0.0'), 0);
  for (const odd of ['', null, undefined, '1.0.0-beta', '1.0.0.0', 'one', '1..0']) assert.equal(View.compareVersions(odd, '1.0.0'), null, String(odd));
});

test('a library level is "Update available" only when both versions are known and the library\'s is newer', () => {
  const level = { slug: 'a', version: '1.2.0' };
  const copy = (version, extra) => Object.assign({ name: 'Gunkata-a', stem: 'a', older: false, version }, extra || {});
  assert.deepEqual(View.installedState(level, []), { state: 'none', installed: '', available: '1.2.0', updated: '' });
  assert.deepEqual(View.installedState(level, null), { state: 'none', installed: '', available: '1.2.0', updated: '' }, 'not known yet: nothing said');
  assert.deepEqual(View.installedState(level, [copy('1.0.0')]), { state: 'update', installed: '1.0.0', available: '1.2.0', updated: '' });
  assert.deepEqual(View.installedState(level, [copy('1.2.0')]), { state: 'installed', installed: '1.2.0', available: '1.2.0', updated: '' });
  assert.equal(View.installedState(level, [copy('1.3.0')]).state, 'installed', 'a newer copy than the library (a test build) is not an update');
  // Copied by hand, by another tool, or by an app before versions were remembered: installed, version not known, never "update".
  assert.deepEqual(View.installedState(level, [copy('')]), { state: 'installed', installed: '', available: '1.2.0', updated: '' });
  assert.equal(View.installedState({ slug: 'a' }, [copy('1.0.0')]).state, 'installed', 'a library level without a version');
  // An older copy next to the current one: the newest known version counts.
  assert.equal(View.installedState(level, [copy('', { name: 'WhipFit-a-v3', older: true }), copy('1.2.0')]).state, 'installed');
  assert.equal(View.installedState(level, [copy('1.0.0', { stem: 'b' })]).state, 'none', 'another level');
  const levels = [level, { slug: 'b', version: '2.0.0' }, { slug: 'c', version: '1.0.0' }];
  const installed = [copy('1.0.0'), copy('2.0.0', { stem: 'b' }), copy('', { stem: 'c' })];
  assert.deepEqual(View.levelsWithUpdates(levels, installed).map((item) => item.slug), ['a']);
  assert.deepEqual(View.installedText(View.installedState(level, [copy('1.0.0')]), false),
    { word: 'Update available', kind: 'warn', detail: 'Version 1.2.0 is in the library; version 1.0.0 is on your headset.' });
  assert.equal(View.installedText(View.installedState(level, [copy('')]), true).detail, 'It is in your game.');
  assert.equal(View.installedText(View.installedState(level, []), false), null);
  assert.equal(View.updatesLine(1), '1 of your levels has a newer version.');
  assert.equal(View.updatesLine(3), '3 of your levels have a newer version.');
});

test('the library can show only some levels by their slugs', () => {
  const levels = [{ slug: 'a' }, { slug: 'b' }, { slug: 'c' }];
  assert.deepEqual(View.filterLevels(levels, { slugs: ['c', 'a', 'gone'] }).map((l) => l.slug), ['a', 'c']);
  assert.deepEqual(View.filterLevels(levels, { slugs: null }).map((l) => l.slug), ['a', 'b', 'c']);
  assert.deepEqual(View.filterLevels(levels, { slugs: [] }).map((l) => l.slug), []);
});

test('notes are shown until their id has been closed, and only when they say something', () => {
  const notes = { id: '2026-12-levels-2', title: 'New versions', body: 'Two levels were fixed.', levels: ['a'] };
  assert.equal(View.notesToShow(notes, ''), notes);
  assert.equal(View.notesToShow(notes, '2026-12-levels-2'), null);
  assert.equal(View.notesToShow(notes, '2026-11-levels-1'), notes, 'a new id is shown although older notes were closed');
  assert.equal(View.notesToShow(null, ''), null, 'a remote config without notes: nothing');
  assert.equal(View.notesToShow(undefined, undefined), null);
  assert.equal(View.notesToShow({ id: '', title: 'x' }, ''), null);
  assert.equal(View.notesToShow({ id: 'x', title: '', body: '' }, ''), null);
});

test('featured levels come first under the default order only, in the order the config names them', () => {
  const levels = [{ slug: 'a' }, { slug: 'b' }, { slug: 'c' }, { slug: 'd' }];
  const featured = { label: 'Reworked', levels: ['d', 'b', 'gone'] };
  assert.deepEqual(View.featureFirst(levels, featured, 'newest').map((l) => l.slug), ['d', 'b', 'a', 'c']);
  assert.deepEqual(View.featureFirst(levels, featured, 'title').map((l) => l.slug), ['a', 'b', 'c', 'd'], 'another order is left as chosen');
  assert.deepEqual(View.featureFirst(levels, null, 'newest').map((l) => l.slug), ['a', 'b', 'c', 'd'], 'a config without them');
  assert.deepEqual(View.featureFirst(levels, { levels: [] }, 'newest').map((l) => l.slug), ['a', 'b', 'c', 'd']);
  assert.equal(View.featuredLabel({ slug: 'b' }, featured), 'Reworked');
  assert.equal(View.featuredLabel({ slug: 'a' }, featured), '');
  assert.equal(View.featuredLabel({ slug: 'b' }, { levels: ['b'] }), '', 'no label: listed first, no badge');
  assert.equal(View.featuredLabel({ slug: 'b' }, undefined), '');
});

test('a copy with no recorded version is out of date only when it arrived more than a day before the version was published', () => {
  const at = (iso) => Date.parse(iso) / 1000;
  // Published on 5 Dec: the cut is the start of 4 Dec, UTC.
  assert.equal(View.arrivedBefore(at('2026-12-03T23:59:59Z'), '2026-12-05'), true);
  assert.equal(View.arrivedBefore(at('2026-12-04T00:00:00Z'), '2026-12-05'), false, 'the day before counts as the same day');
  assert.equal(View.arrivedBefore(at('2026-12-04T23:30:00Z'), '2026-12-05'), false, 'a time-zone difference is no update');
  assert.equal(View.arrivedBefore(at('2026-12-06T08:00:00Z'), '2026-12-05'), false);
  for (const [seconds, day] of [[null, '2026-12-05'], [undefined, '2026-12-05'], [0, '2026-12-05'], [at('2026-01-01T00:00:00Z'), ''],
    [at('2026-01-01T00:00:00Z'), null], [at('2026-01-01T00:00:00Z'), '5 Dec 2026'], [at('2026-01-01T00:00:00Z'), '2026-02-30']]) {
    assert.equal(View.arrivedBefore(seconds, day), false, String(seconds) + ' ' + String(day));
  }
  const level = { slug: 'a', version: '1.1.0', updated: '2026-12-05' };
  const copy = (arrived, extra) => Object.assign({ name: 'Gunkata-a', stem: 'a', older: false, version: '', arrived }, extra || {});
  const old = at('2026-11-20T10:00:00Z');
  assert.deepEqual(View.installedState(level, [copy(old)]), { state: 'update', installed: '', available: '1.1.0', updated: '2026-12-05' });
  assert.equal(View.installedState(level, [copy(at('2026-12-04T12:00:00Z'))]).state, 'installed');
  assert.equal(View.installedState(level, [copy(null)]).state, 'installed', 'no arrival time: plain "Installed"');
  assert.equal(View.installedState({ slug: 'a', version: '1.1.0' }, [copy(old)]).state, 'installed', 'no published date: plain "Installed"');
  assert.equal(View.installedState(level, [copy(old, { name: 'WhipFit-a-v2', older: true }), copy(null)]).state, 'installed', 'a copy whose time is not known may be the new one');
  assert.equal(View.installedState(level, [copy(old, { name: 'WhipFit-a-v2', older: true }), copy(at('2026-12-06T00:00:00Z'))]).state, 'installed', 'the newest copy counts');
  // Once the app has sent it, the recorded version takes over, whatever the dates say.
  assert.equal(View.installedState(level, [copy(old, { version: '1.1.0' })]).state, 'installed');
  assert.equal(View.installedState(level, [copy(at('2026-12-20T00:00:00Z'), { version: '1.0.0' })]).state, 'update');
  assert.deepEqual(View.installedText(View.installedState(level, [copy(old)]), false),
    { word: 'Update available', kind: 'warn', detail: 'A newer version (1.1.0) was published on 5 Dec 2026; yours was installed before that.' });
  assert.equal(View.installedText(View.installedState({ slug: 'a', updated: '2026-12-05' }, [copy(old)]), true).detail,
    'A newer version was published on 5 Dec 2026; yours was installed before that.');
});

// ---------------------------------------------------------------- My levels

const mine = (extra) => Object.assign({ id: 'a', title: 'A', kind: 'gunkata', sha256: 'new', remote_zip: 'Gunkata-my_a.zip', remote_folder: 'Gunkata-my_a', installs: {}, added: 1765238400, updated: 1765238400, revision: 1 }, extra || {});

test('a level of one\'s own is installed when the list holds its ZIP or its folder, and current only when the build matches', () => {
  assert.equal(View.minePlace(false, 'Q1'), 'Q1');
  assert.equal(View.minePlace(true, 'Q1'), 'steam-pc');
  assert.equal(View.mineState(mine(), null, 'Q1'), 'unknown', 'no list to look in');
  assert.equal(View.mineState(mine(), [], 'Q1'), 'none');
  assert.equal(View.mineState(mine(), [{ name: 'Gunkata-my_a', location: 'zip' }], 'Q1'), 'none', 'the folder name in the import folder is not its ZIP');
  assert.equal(View.mineState(mine(), [{ name: 'Gunkata-my_ab.zip', location: 'zip' }], 'Q1'), 'none');
  assert.equal(View.mineState(mine(), [{ name: 'GUNKATA-MY_A.ZIP', location: 'zip' }], 'Q1'), 'newer', 'case is ignored; no record of the build: a newer one is ready');
  assert.equal(View.mineState(mine({ installs: { Q1: { sha256: 'new' } } }), [{ name: 'gunkata-my_a', location: 'mix' }], 'Q1'), 'current');
  assert.equal(View.mineState(mine({ installs: { Q1: { sha256: 'old' } } }), [{ name: 'Gunkata-my_a', location: 'mix' }], 'Q1'), 'newer');
  assert.equal(View.mineState(mine({ installs: { Q2: { sha256: 'new' } } }), [{ name: 'Gunkata-my_a', location: 'mix' }], 'Q1'), 'newer', 'the record of another headset says nothing about this one');
  assert.deepEqual(View.mineCopies(mine(), [{ name: 'Gunkata-my_a.zip', location: 'zip' }, { name: 'Gunkata-my_a', location: 'mix' }, { name: 'Gunkata-b', location: 'mix' }]).map((item) => item.location), ['zip', 'mix']);
});

test('the words and buttons of a level of one\'s own follow its state and where you play', () => {
  assert.equal(View.mineStateText('current', false).word, 'Installed');
  assert.match(View.mineStateText('current', true).detail, /in your game/);
  assert.equal(View.mineStateText('newer', false).word, 'Installed: a newer build is ready');
  assert.equal(View.mineStateText('none', false).word, 'Not installed');
  assert.equal(View.mineStateText('unknown', false).word, 'No headset to check');
  assert.equal(View.mineStateText('unknown', true).word, 'No game to check');
  assert.deepEqual(View.mineActions(mine(), 'none', false), { install: 'Install', replace: false, remove: '', submit: true });
  assert.deepEqual(View.mineActions(mine(), 'current', false), { install: 'Reinstall', replace: true, remove: 'Remove from headset', submit: true });
  assert.deepEqual(View.mineActions(mine({ kind: 'stock' }), 'newer', true), { install: 'Install the newer build', replace: true, remove: 'Remove from game', submit: false });
  assert.equal(View.mineKind(mine()).label, 'Gunkata level');
  assert.equal(View.mineKind(mine({ kind: 'stock' })).label, 'Stock-game level');
  assert.match(View.mineKind(mine({ kind: 'stock' })).line, /unmodified game/);
  assert.equal(View.mineDates(mine()), 'Added 2025-12-09');
  assert.equal(View.mineDates(mine({ revision: 2, updated: 1765411200 })), 'Added 2025-12-09 · Updated 2025-12-11 (build 2)');
});

test('what adding and importing say', () => {
  assert.equal(View.addOutcomeText('added', 'Song - World').line, 'Added: Song - World.');
  assert.equal(View.addOutcomeText('updated', 'x').line, 'Updated: this replaces the build you added before.');
  assert.equal(View.addOutcomeText('same', 'x').line, 'This exact build is already in My levels.');
  assert.deepEqual(View.importAnnouncements([{ id: 'one', title: 'One', outcome: 'added' }, { id: 'two', title: 'Two', outcome: 'updated' }, { id: 'three', title: 'Three', outcome: 'same' }]),
    [{ id: 'one', outcome: 'added', text: 'Added from your assistant: One' },
      { id: 'two', outcome: 'updated', text: 'Updated from the hand-off folder: Two. The build you had before is kept.' }]);
  assert.equal(View.untouchedLine('current', false), 'Nothing on your headset changed.');
  assert.equal(View.untouchedLine('newer', true), 'Nothing in your game changed.');
  assert.equal(View.untouchedLine('none', false), '');
  assert.equal(View.untouchedLine('unknown', true), '');
  assert.deepEqual(View.importAnnouncements(undefined), []);
});

test('My levels is read again when asked, but not while a read is on its way, and not on every return of the window', () => {
  assert.equal(View.mineRefreshDue('open', 1000, 900, false), true);
  assert.equal(View.mineRefreshDue('open', 1000, 900, true), false);
  assert.equal(View.mineRefreshDue('focus', 1000, 0, false), true, 'never read yet');
  assert.equal(View.mineRefreshDue('focus', 5000, 2000, false), false);
  assert.equal(View.mineRefreshDue('focus', 2000 + View.MINE_FOCUS_GAP, 2000, false), true);
  assert.equal(View.mineRefreshDue('focus', 9e9, 1, true), false);
});

test('a job installing a level of one\'s own is named and staged before the backend answers', () => {
  assert.equal(View.jobTitle('install_mine', { level: { title: 'Mine' } }, false, true), 'Installing “Mine” in Pistol Whip');
  assert.equal(View.jobTitle('install_mine', { level: { title: 'Mine' } }, false, false), 'Sending “Mine” to the headset');
  assert.deepEqual(View.plannedSteps('install_mine', false, false).map((step) => step.label), View.MINE_STAGES);
  assert.equal(View.plannedSteps('install_mine', false, true)[0].state, 'running');
  assert.deepEqual(View.plannedSteps('install_mine', false, true).map((step) => step.label), View.MINE_STEAM_STAGES);
});

test('a level that keeps its earlier build says how it was replaced, and what restoring did', () => {
  assert.equal(View.previousLine(mine()), '', 'nothing kept: nothing said');
  assert.equal(View.previousLine(mine({ has_previous: true, updated: 1765411200, updated_from: 'inbox' })),
    'Updated 2025-12-11 from the hand-off folder (your assistant or a terminal). The build from before is kept.');
  assert.equal(View.previousLine(mine({ has_previous: true, updated: 1765411200, updated_from: 'button' })), 'Updated 2025-12-11: you added a newer build. The build from before is kept.');
  assert.equal(View.previousLine(mine({ has_previous: true, updated: 1765411200, updated_from: '' })), 'Updated 2025-12-11. The build from before is kept.');
  assert.equal(View.restoredText('Song - World'), 'Restored the previous build of Song - World. The newer one is kept: press Restore previous build again to go back to it.');
});
