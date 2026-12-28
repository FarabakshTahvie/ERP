// فرم بنر: جابه‌جایی تقویم شمسی و قمری و نمایش معادل. تبدیل فقط در سرور است.
(function () {
  'use strict';
  var form = document.querySelector('[data-banner-form]');
  if (!form) return;
  var url = form.getAttribute('data-convert-url');
  var offset = form.querySelector('[name="hijri_offset"]');

  form.querySelectorAll('[data-date-group]').forEach(function (group) {
    var prefix = group.getAttribute('data-date-group');
    var out = group.querySelector('[data-date-equivalent]');
    function field(name) { return group.querySelector('[name="' + prefix + '_' + name + '"]'); }
    var jalali = field('date'), seq = 0;

    function calendar() {
      var checked = group.querySelector('input[type="radio"]:checked');
      return checked ? checked.value : 'jalali';
    }
    function setSelect(select, value) {
      if (!select.querySelector('option[value="' + value + '"]')) {
        var option = document.createElement('option');
        option.value = value;
        option.textContent = String(value).replace(/\d/g, function (d) { return '۰۱۲۳۴۵۶۷۸۹'[d]; });
        select.appendChild(option);
      }
      select.value = value;
    }
    function sync() {
      var ticket = ++seq, mode = calendar();
      var query = new URLSearchParams({ calendar: mode, offset: offset.value });
      if (mode === 'jalali') query.set('date', jalali.value);
      else ['hy', 'hm', 'hd'].forEach(function (k) { query.set(k, field(k).value); });
      fetch(url + '?' + query.toString(), { credentials: 'same-origin' })
        .then(function (r) { return r.json(); })
        .then(function (res) {
          if (ticket !== seq) return;
          if (!res.ok) { out.textContent = res.error; return; }
          if (mode === 'jalali') ['hy', 'hm', 'hd'].forEach(function (k) { setSelect(field(k), res[k]); });
          else jalali.value = res.jalali;
          out.textContent = res.label;
        })
        .catch(function () { out.textContent = 'تبدیل تاریخ انجام نشد؛ اتصال را بررسی کنید.'; });
    }

    group.addEventListener('change', function (e) {
      if (e.target.type === 'radio') {
        group.querySelectorAll('[data-calendar-panel]').forEach(function (panel) {
          panel.classList.toggle('hidden', panel.getAttribute('data-calendar-panel') !== calendar());
        });
      }
      if (e.target.type !== 'time') sync();
    });
    offset.addEventListener('change', sync);
  });
})();
