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
  assert.deepEqual(steps[0], { label: 'one', state: 'running', detail: 'Encoding' });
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
