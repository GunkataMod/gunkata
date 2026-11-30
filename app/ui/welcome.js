// The welcome note: shown once on the very first launch, and at any time on the "About Gunkata" page.
//
// This is the one place to edit its wording. Each entry of `paragraphs` is one paragraph. A paragraph
// may be written as { text, tip }: `tip` is a sentence that is only shown when the app has a tip page
// (TIP_URL in core/src/config.rs); without one, the sentence and the tip button are left out.
(function (root) {
  'use strict';
  const note = {
    title: 'Welcome to Gunkata',
    paragraphs: [
      'I made this because I play this game almost every day for my health. On hard, in a weighted vest, it is a brutal workout, and after five years I wanted new levels to sweat through.',
      'Making a great level by hand is hard, much harder than in other rhythm games, so there have never been as many as the game deserves. Gunkata lets you point your own AI assistant at a song and a theme and get a level that moves you: shoot, dodge, punch, all on the beat.',
      { text: 'It is free and open source, and it will stay that way. Fork it, change it, contribute. On this computer it works with a Meta Quest; the Windows app also works with Pistol Whip on Steam.',
        steam: 'It is free and open source, and it will stay that way. Fork it, change it, contribute. It works with a Meta Quest, and with Pistol Whip on Steam on this PC.' },
      { text: 'If it gets you moving, a star on GitHub helps other players find it.',
        tip: 'And if you would like to chip in toward hosting and upkeep, there is a tip button. No pressure either way.' },
    ],
    signoff: 'Thanks for trying it. Mike',
    buttons: { star: 'Star on GitHub', tip: 'Leave a tip', start: 'Get started' },
    // Who this is for. Shown under the note, on the welcome window and on the About page.
    audience: 'Who this is for: owners of the Meta Quest Store version of Pistol Whip (1.6.0.2). The Windows app also supports the Steam version (1.6.0.3, experimental). Other copies of the game are not supported, and the project gives no help obtaining the game any other way.',
    // The same on Windows, where the app offers Steam too.
    audienceSteam: 'Who this is for: owners of Pistol Whip from the Meta Quest Store (1.6.0.2, on a Quest) or from Steam (1.6.0.3, on this PC; Steam support is experimental). Other copies of the game are not supported, and the project gives no help obtaining the game any other way.',
    notice: 'Gunkata is an unofficial fan project. It is not affiliated with, endorsed by or supported by Cloudhead Games, the developer of Pistol Whip, or by Meta.',
  };
  if (typeof module !== 'undefined' && module.exports) module.exports = note;
  else root.Welcome = note;
})(typeof window !== 'undefined' ? window : globalThis);
