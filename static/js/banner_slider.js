// اسلایدر بنر زیر هدر. فقط وقتی بیش از یک بنر فعال است کاری می‌کند.
(function () {
  'use strict';
  var DELAY = 6000;
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  document.querySelectorAll('[data-banner]').forEach(function (root) {
    var track = root.querySelector('[data-banner-track]');
    var slides = root.querySelectorAll('[data-banner-slide]');
    if (!track || slides.length < 2) return;
    var dots = root.querySelectorAll('[data-banner-dot]');
    var pauseButton = root.querySelector('[data-banner-pause]');
    var index = 0, timer = null, settle = null, stopped = !!reduce, hover = false, focused = false;

    function mark(i) {
      index = i;
      dots.forEach(function (dot, n) {
        if (n === i) dot.setAttribute('aria-current', 'true'); else dot.removeAttribute('aria-current');
      });
    }
    // فاصله‌ی واقعی تا اسلاید؛ مستقل از جهت RTL و بدون جابه‌جایی عمودی صفحه
    function offsetOf(slide) { return slide.getBoundingClientRect().left - track.getBoundingClientRect().left; }
    function go(i) {
      var next = (i + slides.length) % slides.length;
      track.scrollBy({ left: offsetOf(slides[next]), behavior: reduce ? 'auto' : 'smooth' });
      mark(next);
    }
    function schedule() {
      clearInterval(timer);
      timer = null;
      if (stopped || hover || focused || document.hidden) return;
      timer = setInterval(function () { go(index + 1); }, DELAY);
    }
    function paintPause() {
      if (!pauseButton) return;
      var icons = pauseButton.querySelectorAll('svg');
      pauseButton.setAttribute('aria-pressed', String(stopped));
      if (icons.length === 2) {
        icons[0].classList.toggle('hidden', stopped);
        icons[1].classList.toggle('hidden', !stopped);
      }
    }

    root.addEventListener('click', function (e) {
      if (e.target.closest('[data-banner-prev]')) go(index - 1);
      else if (e.target.closest('[data-banner-next]')) go(index + 1);
      else if (e.target.closest('[data-banner-pause]')) { stopped = !stopped; paintPause(); }
      else {
        var dot = e.target.closest('[data-banner-dot]');
        if (!dot) return;
        go(Array.prototype.indexOf.call(dots, dot));
      }
      schedule();
    });
    root.addEventListener('mouseenter', function () { hover = true; schedule(); });
    root.addEventListener('mouseleave', function () { hover = false; schedule(); });
    root.addEventListener('focusin', function () { focused = true; schedule(); });
    root.addEventListener('focusout', function () { focused = false; schedule(); });
    document.addEventListener('visibilitychange', schedule);
    track.addEventListener('scroll', function () {
      clearTimeout(settle);
      settle = setTimeout(function () {
        var best = 0;
        slides.forEach(function (slide, n) {
          if (Math.abs(offsetOf(slide)) < Math.abs(offsetOf(slides[best]))) best = n;
        });
        mark(best);
      }, 120);
    }, { passive: true });

    paintPause();
    schedule();
  });
})();
