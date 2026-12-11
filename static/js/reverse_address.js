(function () {
  var area = document.getElementById('address-text');
  var url = area && area.dataset.reverseUrl;
  if (!area || !url) return;
  var cityEl = document.getElementById('id_city');
  var note = document.querySelector('[data-address-note]');
  var box = document.querySelector('[data-address-suggest]');
  var textEl = box && box.querySelector('[data-address-suggest-text]');
  var useBtn = box && box.querySelector('[data-address-suggest-use]');
  var lastKey = '', lastAuto = '', pendingText = '', timer = null, seq = 0;

  function say(text) {
    if (!note) return;
    note.textContent = text || '';
    note.classList.toggle('hidden', !text);
  }
  function hideSuggest() {
    pendingText = '';
    if (box) box.classList.add('hidden');
  }
  function showSuggest(text) {
    if (!box || !textEl) return;
    pendingText = text;
    textEl.textContent = text;
    box.classList.remove('hidden');
  }
  function apply(text) {
    area.value = text;
    lastAuto = text;
    hideSuggest();
  }
  if (useBtn) useBtn.addEventListener('click', function () { if (pendingText) apply(pendingText); });

  function fetchAddress(lat, lng) {
    var key = lat.toFixed(6) + ',' + lng.toFixed(6);
    if (key === lastKey) return;
    lastKey = key;
    clearTimeout(timer);
    timer = setTimeout(function () {
      var mine = ++seq;
      say('در حال دریافت آدرس از نقشه...');
      fetch(url + '?lat=' + encodeURIComponent(lat.toFixed(6)) + '&lng=' + encodeURIComponent(lng.toFixed(6)),
            { credentials: 'same-origin', headers: { 'X-Requested-With': 'XMLHttpRequest' } })
        .then(function (r) {
          return r.json().catch(function () { return { ok: false, error: 'دریافت آدرس ممکن نشد؛ آدرس را دستی بنویسید.' }; });
        })
        .then(function (d) {
          if (mine !== seq) return;
          if (!d.ok) { lastKey = ''; say(d.error || 'دریافت آدرس ممکن نشد؛ آدرس را دستی بنویسید.'); return; }
          say('');
          if (cityEl) cityEl.value = d.city || '';
          var text = d.address || '';
          if (!text) return;
          var current = area.value.trim();
          if (!current || current === lastAuto) apply(text); else showSuggest(text);
        })
        .catch(function () {
          if (mine !== seq) return;
          lastKey = '';
          say('دریافت آدرس ممکن نشد؛ آدرس را دستی بنویسید.');
        });
    }, 400);
  }

  document.addEventListener('fb:point-set', function (e) {
    var d = e.detail || {};
    if (isFinite(d.lat) && isFinite(d.lng)) fetchAddress(d.lat, d.lng);
  });
})();
