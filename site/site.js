// Small things: copy the starter prompt, play the silent clips only for people who have not asked for less motion,
// and give the levels carousel its buttons, current tab and arrow keys (without this file it is a sideways-scrolling strip).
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

  // The levels carousel. Nothing moves unless the person asks: no auto-advance.
  var carousel = document.getElementById('levels');
  var track = document.getElementById('level-track');
  if (carousel && track) {
    var slides = Array.prototype.slice.call(track.querySelectorAll('.slide'));
    var tabs = Array.prototype.slice.call(carousel.querySelectorAll('.car-tabs a'));
    var buttons = carousel.querySelectorAll('.car-btn');
    var current = -1;
    var still = function () { return window.matchMedia('(prefers-reduced-motion: reduce)').matches; };
    carousel.classList.add('js');
    // The strip is as tall as the slide on show, so a short slide leaves no hole under it.
    var fit = function () {
      if (current >= 0) track.style.height = slides[current].offsetHeight + 'px';
    };
    var mark = function (index) {
      if (index === current) return;
      current = index;
      fit();
      tabs.forEach(function (tab, i) {
        if (i === index) tab.setAttribute('aria-current', 'true'); else tab.removeAttribute('aria-current');
      });
      // A slide's clip stops when the slide leaves; the observer above starts the one on screen.
      slides.forEach(function (slide, i) {
        if (i === index) return;
        Array.prototype.forEach.call(slide.querySelectorAll('video'), function (clip) { clip.pause(); });
      });
    };
    var nearest = function () {
      var width = track.clientWidth || 1;
      return Math.max(0, Math.min(slides.length - 1, Math.round(track.scrollLeft / width)));
    };
    var target = null, release = 0;
    var go = function (index, instant) {
      index = (index + slides.length) % slides.length;
      // While a smooth scroll passes other slides, keep the tab on where it is going.
      target = index;
      clearTimeout(release);
      release = setTimeout(function () { target = null; mark(nearest()); }, 1200);
      track.scrollTo({ left: slides[index].offsetLeft, behavior: instant || still() ? 'auto' : 'smooth' });
      mark(index);
    };
    var pending = false;
    track.addEventListener('scroll', function () {
      if (pending) return;
      pending = true;
      window.requestAnimationFrame(function () {
        pending = false;
        var index = nearest();
        if (target !== null) { if (index !== target) return; target = null; }
        mark(index);
      });
    }, { passive: true });
    tabs.forEach(function (tab, i) {
      tab.addEventListener('click', function (event) { event.preventDefault(); go(i); });
    });
    Array.prototype.forEach.call(buttons, function (button) {
      button.hidden = false;
      button.addEventListener('click', function () { go(current + Number(button.getAttribute('data-step'))); });
    });
    carousel.addEventListener('keydown', function (event) {
      if (event.target.tagName === 'VIDEO' || event.altKey || event.ctrlKey || event.metaKey) return;
      if (event.key === 'ArrowRight') { event.preventDefault(); go(current + 1); }
      else if (event.key === 'ArrowLeft') { event.preventDefault(); go(current - 1); }
    });
    // A link to a slide (#level-hotel) opens on it.
    var start = 0;
    slides.forEach(function (slide, i) { if (location.hash === '#' + slide.id) start = i; });
    go(start, true);
    window.addEventListener('resize', function () { fit(); go(current, true); });
    window.addEventListener('load', fit);
    Array.prototype.forEach.call(track.querySelectorAll('img'), function (img) { img.addEventListener('load', fit); });
  }
})();
