// کلیک تفویضی روی ردیف‌های جدول (tr[data-href]). روی محتوای swap‌شده‌ی htmx هم کار می‌کند.
// لینک واقعی ردیف داخل سلول است؛ این فایل فقط کلیک روی بقیه‌ی ردیف را پوشش می‌دهد.
(function () {
  'use strict';

  var ROW = 'tr[data-href]';
  var IGNORE = 'a, button, input, select, textarea, label, summary, [role="button"], [data-row-ignore]';

  function rowFor(event) {
    var target = event.target;
    if (!target || !target.closest) return null;
    var row = target.closest(ROW);
    if (!row) return null;
    var control = target.closest(IGNORE);
    return control && row.contains(control) ? null : row;
  }

  function hasSelection() {
    var selection = window.getSelection ? window.getSelection() : null;
    return !!selection && selection.toString() !== '';
  }

  function wantsNewTab(event) {
    return event.ctrlKey || event.metaKey || event.shiftKey;
  }

  function openInNewTab(row) {
    window.open(row.getAttribute('data-href'), '_blank', 'noopener');
  }

  // جلوی اسکرول خودکارِ کلیک وسط و انتخاب متن یا خانه با Ctrl و Shift
  document.addEventListener('mousedown', function (e) {
    if ((e.button === 1 || (e.button === 0 && wantsNewTab(e))) && rowFor(e)) e.preventDefault();
  });

  document.addEventListener('click', function (e) {
    if (e.defaultPrevented || e.button !== 0) return;
    var row = rowFor(e);
    if (!row) return;
    // کلید کمکی پیش از بررسی انتخاب متن: فایرفاکس با Ctrl خانه‌ی جدول را انتخاب می‌کند
    if (wantsNewTab(e)) { openInNewTab(row); return; }
    if (hasSelection()) return;
    window.location.assign(row.getAttribute('data-href'));
  });

  document.addEventListener('auxclick', function (e) {
    if (e.defaultPrevented || e.button !== 1) return;
    var row = rowFor(e);
    if (!row) return;
    e.preventDefault();
    openInNewTab(row);
  });
})();
