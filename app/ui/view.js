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
    return FEATURE_NAMES[feature] || feature;
  }

  // "all", "stock" (plays on the unmodified game) or "kit" (needs the mod kit).
  function filterLevels(levels, filter) {
    return levels.filter((level) => filter === 'all' || (filter === 'kit') === (level.requires.length > 0));
  }

  function songLine(level) {
    return [level.song && level.song.artist, level.song && level.song.title].filter(Boolean).join(' – ');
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
    } else {
      step.state = event.state;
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

  // The first-run guide: four steps, each "done", "current" (the first one not done) or "todo".
  // `data` is what the backend's `devices` command returned, or null while it is still looking.
  function setupSteps(data, supportedVersion) {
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
            + (version === supportedVersion ? 'Every level works, including those that need the mod kit.'
              : 'Levels marked "stock game" work. The mod kit needs version ' + supportedVersion + ', so levels that need it will not.')
          : usable.length ? 'Pistol Whip is not on this headset. Install your copy from the Meta store and start it once.'
          : 'The app checks that Pistol Whip is installed and which version it is.' },
    ];
    let current = false;
    return steps.map((step) => {
      const state = step.done ? 'done' : current ? 'todo' : 'current';
      if (!step.done) current = true;
      return { id: step.id, title: step.title, detail: step.detail, link: step.link || '', state };
    });
  }

  const api = { clock, featureName, filterLevels, songLine, pickHeadset, applyProgress, audioSummary, setupSteps };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.View = api;
})(typeof window !== 'undefined' ? window : globalThis);
