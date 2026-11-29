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
