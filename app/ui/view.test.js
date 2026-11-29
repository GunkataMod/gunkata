const test = require('node:test');
const assert = require('node:assert');
const View = require('./view.js');

test('durations read as minutes and seconds', () => {
  assert.equal(View.clock(235.0093), '3:55');
  assert.equal(View.clock(59.6), '1:00');
  assert.equal(View.clock(undefined), '0:00');
});

test('the library filters stock-game and mod-kit levels', () => {
  const levels = [{ slug: 'a', requires: [] }, { slug: 'b', requires: ['obstacleSet:Hidden'] }];
  assert.deepEqual(View.filterLevels(levels, 'all').map((l) => l.slug), ['a', 'b']);
  assert.deepEqual(View.filterLevels(levels, 'stock').map((l) => l.slug), ['a']);
  assert.deepEqual(View.filterLevels(levels, 'kit').map((l) => l.slug), ['b']);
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
  const states = (data) => View.setupSteps(data, '1.6.0.2').map((step) => step.state);
  assert.deepEqual(states(null), ['current', 'todo', 'todo', 'todo']);
  assert.deepEqual(states({ devices: [] }), ['current', 'todo', 'todo', 'todo']);
  const waiting = { devices: [{ serial: 'Q', usable: false, state: 'unauthorized', problem: 'Not yet allowed.', fix: 'Choose Allow.' }] };
  assert.deepEqual(states(waiting), ['done', 'done', 'current', 'todo']);
  assert.match(View.setupSteps(waiting, '1.6.0.2')[2].detail, /Choose Allow/);
  const noGame = { devices: [{ serial: 'Q', model: 'Quest 3', usable: true, game: { installed: false } }] };
  assert.deepEqual(states(noGame), ['done', 'done', 'done', 'current']);
  assert.match(View.setupSteps(noGame, '1.6.0.2')[3].detail, /not on this headset/);
  const ready = { devices: [{ serial: 'Q', model: 'Quest 3', usable: true, game: { installed: true, version: '1.6.0.2' } }] };
  assert.deepEqual(states(ready), ['done', 'done', 'done', 'done']);
  assert.match(View.setupSteps(ready, '1.6.0.2')[3].detail, /Every level works/);
  const newer = { devices: [{ serial: 'Q', usable: true, game: { installed: true, version: '1.7.0' } }] };
  assert.deepEqual(states(newer), ['done', 'done', 'done', 'done']);
  assert.match(View.setupSteps(newer, '1.6.0.2')[3].detail, /made for version 1\.6\.0\.2.*cannot be completed/);
  // The developer-mode step is words only: an address to read, never a link the app opens.
  assert.match(View.setupSteps(null, '1.6.0.2')[0].link, /^developers\.meta\.com/);
});

test('the install page says where the enemy movements come from', () => {
  const note = View.sequencesNote({ sequences: ['__DefaultEnemySequence', 'BeatSpawn_Stationary'] });
  assert.match(note, /no audio and nothing of the game's/);
  assert.match(note, /names 2 of the game's enemy movements/);
  assert.match(note, /your own copy of Pistol Whip/);
  assert.match(note, /1\.6 GB.*deleting the copy/);
  assert.doesNotMatch(View.sequencesNote({ sequences: [] }), /1\.6 GB/);
  assert.doesNotMatch(View.sequencesNote({}), /1\.6 GB/);
});
