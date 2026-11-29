// Two small things: copy the starter prompt, and play the silent clips only for people who have not asked for less motion.
(function () {
  'use strict';
  var button = document.getElementById('copy-prompt');
  var text = document.getElementById('prompt-text');
  if (button && text && navigator.clipboard) {
    button.hidden = false;
    button.addEventListener('click', function () {
      navigator.clipboard.writeText(text.textContent.trim()).then(function () {
        button.textContent = 'Copied';
        setTimeout(function () { button.textContent = 'Copy prompt'; }, 1800);
      });
    });
  }
  var reel = document.getElementById('reel');
  if (reel && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    reel.muted = true;
    reel.loop = true;
    reel.removeAttribute('controls');
    var played = reel.play();
    if (played && played.catch) played.catch(function () { reel.setAttribute('controls', ''); });
  }
  // The level loops load and play only while they are on screen.
  var loops = document.querySelectorAll('video.loop');
  if (loops.length && 'IntersectionObserver' in window && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    var watch = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        var clip = entry.target;
        if (!entry.isIntersecting) { clip.pause(); return; }
        clip.muted = true;
        clip.removeAttribute('controls');
        var started = clip.play();
        if (started && started.catch) started.catch(function () { clip.setAttribute('controls', ''); });
      });
    }, { threshold: 0.35 });
    Array.prototype.forEach.call(loops, function (clip) { watch.observe(clip); });
  }
})();
