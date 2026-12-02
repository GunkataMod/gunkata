// The page works without this file: the trailer has its own controls, the posters jump to their levels stacked
// below the wall, and the prompt can be selected by hand. This adds the trailer's muted autoplay with its sound and
// pause buttons, the poster wall's one-open-at-a-time panels, and the prompt's copy button.
(function () {
  'use strict';
  var still = function () { return window.matchMedia('(prefers-reduced-motion: reduce)').matches; };
  var saveData = navigator.connection && navigator.connection.saveData;

  // ---------------------------------------------------------------- copy the prompt
  var copy = document.getElementById('copy-prompt');
  var promptText = document.getElementById('prompt-text');
  if (copy && promptText && navigator.clipboard) {
    copy.hidden = false;
    copy.addEventListener('click', function () {
      navigator.clipboard.writeText(promptText.textContent.trim()).then(function () {
        copy.textContent = 'Copied';
        setTimeout(function () { copy.textContent = 'Copy prompt'; }, 1800);
      });
    });
  }

  // ---------------------------------------------------------------- the trailer
  // One interface over the two sources: a <video> from the site, or a YouTube player (site/build.py, TRAILER).
  var box = document.querySelector('#trailer .trailer-media');
  var soundBtn = document.getElementById('sound');
  var pauseBtn = document.getElementById('pause');
  var setLabel = function (button, text) { button.querySelector('.tc-label').textContent = text; };
  var wire = function (player) {
    var showSound = function () {
      var on = !player.muted();
      soundBtn.classList.toggle('on', on);
      setLabel(soundBtn, on ? 'Turn sound off' : 'Turn sound on');
    };
    var showPause = function () {
      var paused = player.paused();
      pauseBtn.classList.toggle('paused', paused);
      setLabel(pauseBtn, paused ? 'Play' : 'Pause');
    };
    soundBtn.hidden = false;
    pauseBtn.hidden = false;
    soundBtn.addEventListener('click', function () {
      player.setMuted(!player.muted());
      if (!player.muted() && player.paused()) player.play();
      showSound(); showPause();
    });
    pauseBtn.addEventListener('click', function () {
      if (player.paused()) player.play(); else player.pause();
      showPause();
    });
    player.onChange = function () { showSound(); showPause(); };
    showSound(); showPause();
  };

  if (box && soundBtn && pauseBtn && box.getAttribute('data-kind') === 'file') {
    var video = box.querySelector('video');
    var player = {
      muted: function () { return video.muted; },
      setMuted: function (m) { video.muted = m; if (!m && video.volume === 0) video.volume = 1; },
      paused: function () { return video.paused; },
      play: function () { var p = video.play(); if (p && p.catch) p.catch(function () {}); },
      pause: function () { video.pause(); }
    };
    // A file that is not there (the trailer is not hosted yet): leave the poster frame and no buttons.
    var source = video.querySelector('source');
    var failed = false;
    if (source) source.addEventListener('error', function () { failed = true; soundBtn.hidden = true; pauseBtn.hidden = true; video.removeAttribute('controls'); });
    video.muted = true;
    if (!still() && !saveData) {
      // Muted autoplay, started once the page has loaded so the trailer never holds up the rest of it.
      var start = function () {
        if (failed) return;
        video.removeAttribute('controls');
        video.preload = 'auto';
        wire(player);
        ['play', 'pause', 'volumechange'].forEach(function (name) { video.addEventListener(name, function () { player.onChange && player.onChange(); }); });
        var p = video.play();
        if (p && p.catch) p.catch(function () { video.setAttribute('controls', ''); soundBtn.hidden = true; pauseBtn.hidden = true; });
      };
      if (document.readyState === 'complete') start(); else window.addEventListener('load', start);
    }
    // With reduced motion or Save-Data the trailer waits, with its own controls, for the visitor to start it.
  }

  if (box && soundBtn && pauseBtn && box.getAttribute('data-kind') === 'youtube' && !still() && !saveData) {
    var id = box.getAttribute('data-id');
    var holder = box.querySelector('.yt-box');
    var ytPlayer = null;
    if (id && holder) {
      window.onYouTubeIframeAPIReady = function () {
        var yt = new window.YT.Player('yt-player', {
          host: 'https://www.youtube-nocookie.com', videoId: id,
          playerVars: { autoplay: 1, mute: 1, loop: 1, playlist: id, controls: 0, playsinline: 1, rel: 0, modestbranding: 1 },
          events: {
            onReady: function () {
              holder.hidden = false;
              // The poster stays underneath, keeping the box its size; the player covers it.
              box.querySelector('.yt-fallback').style.visibility = 'hidden';
              yt.mute(); yt.playVideo();
              ytPlayer = {
                muted: function () { return yt.isMuted(); },
                setMuted: function (m) { if (m) yt.mute(); else { yt.unMute(); yt.setVolume(100); } },
                paused: function () { return yt.getPlayerState() === 2; },
                play: function () { yt.playVideo(); },
                pause: function () { yt.pauseVideo(); }
              };
              wire(ytPlayer);
            },
            onStateChange: function () { if (ytPlayer && ytPlayer.onChange) ytPlayer.onChange(); }
          }
        });
      };
      var load = function () {
        var tag = document.createElement('script');
        tag.src = 'https://www.youtube.com/iframe_api';
        document.head.appendChild(tag);
      };
      if (document.readyState === 'complete') load(); else window.addEventListener('load', load);
    }
  }

  // ---------------------------------------------------------------- the poster wall
  var wall = document.getElementById('wall');
  var stack = document.getElementById('panels');
  if (wall && stack) {
    var posters = Array.prototype.slice.call(wall.querySelectorAll('.poster'));
    var panelOf = function (key) { return document.getElementById('level-' + key); };
    var posterOf = function (key) { return document.getElementById('poster-' + key); };
    var openKey = null;
    var timers = {};
    wall.classList.add('js');
    // Every panel moves into the wall, hidden; the open one is placed after the last poster of its row.
    posters.forEach(function (poster) {
      var key = poster.getAttribute('data-key');
      var panel = panelOf(key);
      poster.setAttribute('role', 'button');
      poster.setAttribute('aria-expanded', 'false');
      poster.setAttribute('aria-controls', panel.id);
      panel.hidden = true;
      wall.appendChild(panel);
      var close = panel.querySelector('.p-close');
      close.hidden = false;
      close.addEventListener('click', function () { shut(key, true); });
      poster.addEventListener('click', function (event) {
        event.preventDefault();
        if (openKey === key) shut(key, true); else show(key, true);
      });
      poster.addEventListener('keydown', function (event) {
        if (event.key === ' ' || event.key === 'Spacebar') { event.preventDefault(); poster.click(); }
      });
    });
    stack.classList.add('moved');

    var place = function (key) {
      var tile = posterOf(key).parentNode;
      var top = tile.offsetTop;
      var last = tile;
      var tiles = wall.querySelectorAll('.tile');
      for (var i = 0; i < tiles.length; i++) if (Math.abs(tiles[i].offsetTop - top) < 4) last = tiles[i];
      var panel = panelOf(key);
      if (last.nextElementSibling !== panel) wall.insertBefore(panel, last.nextElementSibling);
    };
    var clips = function (panel, run) {
      Array.prototype.forEach.call(panel.querySelectorAll('video'), function (clip) {
        if (run && !still() && !saveData) {
          clip.muted = true;
          clip.removeAttribute('controls');
          var p = clip.play();
          if (p && p.catch) p.catch(function () { clip.setAttribute('controls', ''); });
        } else clip.pause();
      });
    };
    var shut = function (key, giveFocusBack) {
      var panel = panelOf(key), poster = posterOf(key);
      poster.setAttribute('aria-expanded', 'false');
      panel.classList.remove('open');
      clips(panel, false);
      if (openKey === key) {
        openKey = null;
        if (location.hash === '#' + panel.id) history.replaceState(null, '', location.pathname + location.search);
      }
      clearTimeout(timers[key]);
      timers[key] = setTimeout(function () { if (!panel.classList.contains('open')) panel.hidden = true; }, still() ? 0 : 450);
      if (giveFocusBack) poster.focus();
    };
    var show = function (key, byHand) {
      if (openKey && openKey !== key) shut(openKey, false);
      var panel = panelOf(key), poster = posterOf(key);
      clearTimeout(timers[key]);
      place(key);
      panel.hidden = false;
      void panel.offsetHeight;           // start the transition from the closed state
      panel.classList.add('open');
      poster.setAttribute('aria-expanded', 'true');
      openKey = key;
      history.replaceState(null, '', '#' + panel.id);
      clips(panel, true);
      if (byHand) panel.querySelector('h3').focus({ preventScroll: true });
      // Bring the opened panel (and its poster) into view once the previous one has folded away.
      setTimeout(function () {
        var bottom = panel.getBoundingClientRect().bottom;
        var posterTop = poster.getBoundingClientRect().top;
        if (bottom > window.innerHeight || posterTop < 0) {
          // Scroll up just enough to show the whole panel, but never past the top of its poster.
          var by = Math.min(bottom - window.innerHeight + 24, posterTop - 16);
          if (posterTop < 0) by = posterTop - 16;
          window.scrollTo({ top: Math.max(0, window.scrollY + by), behavior: still() ? 'auto' : 'smooth' });
        }
      }, still() || !byHand ? 0 : 460);
    };
    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' && openKey) shut(openKey, true);
    });
    window.addEventListener('resize', function () { if (openKey) place(openKey); });
    // #level-KEY opens that level on load.
    var fromHash = function () {
      var match = /^#level-([a-z0-9]+)$/.exec(location.hash);
      if (match && posterOf(match[1])) {
        show(match[1], false);
        setTimeout(function () { posterOf(match[1]).scrollIntoView({ block: 'start' }); }, 0);
      }
    };
    fromHash();
    window.addEventListener('hashchange', fromHash);
  }
})();
