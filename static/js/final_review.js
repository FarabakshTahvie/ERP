// بازبینی نهایی: محاسبه‌ی زنده‌ی جدول تسویه، پنجره‌ی تأیید و پنجره‌ی «کالای دیگر».
// شنونده‌ها روی document هستند تا بعد از تعویض #fr-settle-root هم کار کنند.
(function () {
  'use strict';

  var FA = '۰۱۲۳۴۵۶۷۸۹';
  var EPS = 0.00005;
  var nf = new Intl.NumberFormat('fa-IR', { maximumFractionDigits: 4 });
  var picker = null;

  function byId(id) { return document.getElementById(id); }
  function all(root, sel) { return Array.prototype.slice.call(root.querySelectorAll(sel)); }
  function norm(s) {
    return String(s || '')
      .replace(/[۰-۹]/g, function (d) { return FA.indexOf(d); })
      .replace(/[,٬\s]/g, '')
      .replace(/٫/g, '.');
  }
  function money(n) { return nf.format(Math.round(n)).replace(/٬/g, ','); }
  function setAll(sel, text) { all(document, sel).forEach(function (e) { e.textContent = text; }); }

  function settleRoot() {
    var root = byId('fr-settle-root');
    return root && root.hasAttribute('data-settle-root') ? root : null;
  }

  function readRow(input) {
    var tr = input.closest('tr');
    var raw = norm(input.value);
    var value = parseFloat(raw);
    var suggested = parseFloat(input.dataset.suggested);
    if (isNaN(value)) value = suggested;
    return { tr: tr, diff: value - parseFloat(tr.dataset.net), edited: raw !== '' && value !== suggested };
  }

  function recalc() {
    var root = settleRoot();
    if (!root) return;
    var delta = 0, count = 0;
    all(root, '[data-settle-qty]').forEach(function (input) {
      var row = readRow(input);
      var reason = row.tr.querySelector('[data-settle-reason]');
      var moved = Math.abs(row.diff) >= EPS;
      delta += row.diff * parseFloat(row.tr.dataset.unit);
      if (moved) count += 1;
      reason.classList.toggle('hidden', !row.edited);
      reason.required = row.edited;
      row.tr.querySelector('[data-change]').textContent =
        !moved ? 'بدون تغییر' : (row.diff > 0 ? '+' : '−') + nf.format(Math.abs(row.diff));
    });
    var stock = parseFloat(root.dataset.stockCost) + delta;
    setAll('[data-live-stock]', money(stock));
    setAll('[data-live-result]', money(parseFloat(root.dataset.revenue) - stock - parseFloat(root.dataset.recorded)));
    var label = byId('fr-change-count');
    if (label) label.textContent = nf.format(count) + ' قلم تغییر دارد';
  }

  // تبِ فیلد را باز می‌کند (radio درست قبل از tab-content است)
  function reveal(field) {
    var panel = field.closest('.tab-content');
    var radio = panel && panel.previousElementSibling;
    if (radio && radio.type === 'radio') radio.checked = true;
  }

  // توضیح پایانی داخل پنجره پر می‌شود؛ پیش از باز شدن پنجره سنجیده نمی‌شود
  function firstInvalid(form) {
    var fields = Array.prototype.slice.call(form.elements);
    for (var i = 0; i < fields.length; i++) {
      var el = fields[i];
      if (el.id === 'fr-comment' || !el.willValidate) continue;
      if (!el.checkValidity()) return el;
    }
    return null;
  }

  function addLine(list, text) {
    var li = document.createElement('li');
    li.textContent = text;
    list.appendChild(li);
  }

  function buildSummary() {
    var list = byId('fr-confirm-list');
    var root = settleRoot();
    list.textContent = '';
    if (!root) return;
    all(root, '[data-settle-qty]').forEach(function (input) {
      var row = readRow(input);
      if (Math.abs(row.diff) < EPS) return;
      var cover = row.tr.querySelector('input[type="checkbox"]');
      var text = (row.diff > 0 ? 'کسر از انبار: ' : 'برگشت به انبار: ') +
        row.tr.dataset.name + ' — ' + nf.format(Math.abs(row.diff)) + ' ' + row.tr.dataset.unitLabel;
      if (row.diff > 0 && cover && cover.checked) text += ' (همراه ثبت کسری انبار)';
      addLine(list, text);
    });
    if (!list.firstChild) addLine(list, 'از انبار چیزی کم یا برگردانده نمی‌شود.');
  }

  function requestConfirm() {
    var form = byId('fr-settle-form');
    var dialog = byId('fr-confirm-dialog');
    if (!form || !dialog || dialog.open) return;
    recalc();
    var bad = firstInvalid(form);
    if (bad) {
      reveal(bad);
      bad.focus();
      bad.reportValidity();
      return;
    }
    buildSummary();
    dialog.showModal();
    byId('fr-comment').focus();
  }

  // ---------- کالای دیگر ----------
  function consumeError(text) {
    var box = byId('fr-consume-error');
    if (box) box.textContent = text || '';
  }

  function mountPicker() {
    var mount = byId('fr-stock-item-picker');
    var data = byId('fr-stock-items-data');
    var hidden = byId('fr-stock-item-id');
    if (!mount || !data || !hidden || !window.fbItemPicker) return;
    mount.textContent = '';
    hidden.value = '';
    picker = window.fbItemPicker({
      items: JSON.parse(data.textContent || '[]'),
      ariaLabel: 'انتخاب کالا',
      onSelect: function (item) {
        hidden.value = item ? item.id : '';
        if (item) byId('fr-item-error').classList.add('hidden');
      }
    });
    mount.appendChild(picker.el);
  }

  function guardConsume(e, form) {
    consumeError('');
    var missing = !byId('fr-stock-item-id').value;
    if (missing) {
      byId('fr-item-error').classList.remove('hidden');
      if (picker) picker.focus();
    }
    if (missing || !form.reportValidity()) {
      e.preventDefault();
      e.stopPropagation();
    }
  }

  // ---------- رویدادها ----------
  document.addEventListener('input', function (e) {
    var el = e.target;
    if (el && el.form && el.form.id === 'fr-settle-form') recalc();
  });

  document.addEventListener('click', function (e) {
    if (e.target.closest && e.target.closest('[data-fr-confirm]')) requestConfirm();
  });

  // دکمه‌ی submit پنجره «دکمه‌ی پیش‌فرض» فرم است؛ بدون این گارد Enter فرم را بی‌تأیید می‌فرستد
  document.addEventListener('keydown', function (e) {
    var el = e.target;
    if (e.key !== 'Enter' || e.isComposing || !el || el.tagName !== 'INPUT') return;
    if (!el.form || el.form.id !== 'fr-settle-form') return;
    e.preventDefault();
    requestConfirm();
  }, true);

  document.addEventListener('submit', function (e) {
    var form = e.target;
    if (form.id === 'fr-settle-form') {
      var dialog = byId('fr-confirm-dialog');
      if (dialog && !dialog.open) {
        e.preventDefault();
        e.stopPropagation();
        requestConfirm();
      }
      return;
    }
    if (form.id === 'fr-consume-form') guardConsume(e, form);
  }, true);

  document.addEventListener('invalid', function (e) {
    var el = e.target;
    if (!el.form || el.form.id !== 'fr-settle-form' || el.id === 'fr-comment') return;
    var dialog = byId('fr-confirm-dialog');
    if (dialog && dialog.open) dialog.close();
    reveal(el);
  }, true);

  document.addEventListener('fb-consume-done', function () {
    var form = byId('fr-consume-form');
    var dialog = byId('fr-consume-dialog');
    if (form) form.reset();
    mountPicker();
    consumeError('');
    if (dialog && dialog.open) dialog.close();
  });

  ['htmx:responseError', 'htmx:sendError'].forEach(function (name) {
    document.addEventListener(name, function (e) {
      var elt = e.detail && e.detail.elt;
      if (elt && elt.id === 'fr-consume-form') {
        consumeError('ثبت تأیید نشد؛ صفحه را تازه کنید و پیش از تلاش دوباره سابقه‌ی انبار را ببینید.');
      }
    });
  });

  // نشست تمام‌شده صفحه‌ی ورود را با کد ۲۰۰ برمی‌گرداند؛ نباید جای جدول بنشیند
  document.addEventListener('htmx:beforeSwap', function (e) {
    var target = e.detail && e.detail.target;
    if (!target || target.id !== 'fr-settle-root') return;
    if (String(e.detail.serverResponse || '').indexOf('id="fr-settle-root"') !== -1) return;
    e.detail.shouldSwap = false;
    consumeError('پاسخ سرور نامعتبر بود؛ شاید نشست تمام شده. صفحه را تازه کنید.');
  });

  document.addEventListener('htmx:afterSwap', recalc);

  mountPicker();
  recalc();
})();
