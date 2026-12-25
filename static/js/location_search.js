// جستجوی سمت کلاینت روی کارت‌های موقعیت (عنوان، توضیح، مختصات)
(function () {
  'use strict';
  var input = document.querySelector('[data-location-search]');
  if (!input) return;
  var norm = window.fbNormalizeFa || function (s) { return String(s || '').toLowerCase().trim(); };
  function key(s) { return norm(String(s || '').replace(/٫/g, '.')); }
  var cards = Array.prototype.slice.call(document.querySelectorAll('[data-location-card]'));
  var index = cards.map(function (c) { return key(c.dataset.search); });
  var empty = document.querySelector('[data-location-no-result]');
  input.addEventListener('input', function () {
    var tokens = key(input.value).split(' ').filter(Boolean);
    var shown = 0;
    cards.forEach(function (card, i) {
      var ok = tokens.every(function (t) { return index[i].indexOf(t) !== -1; });
      card.classList.toggle('hidden', !ok);
      if (ok) shown++;
    });
    if (empty) empty.classList.toggle('hidden', shown > 0 || !cards.length);
  });
})();
