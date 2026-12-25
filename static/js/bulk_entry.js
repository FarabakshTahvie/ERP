// «ورود در جدول» برای ورود گروهی و انبارگردانی. خروجی همان متن Tab‌جدای کادر paste است؛
// اعتبارسنجی و ثبت فقط در سرور (inventory/bulk.py).
(function () {
  'use strict';
  var FA = '۰۱۲۳۴۵۶۷۸۹', AR = '٠١٢٣٤٥٦٧٨٩';
  var NUMBER = /^[+-]?(\d+(\.\d*)?|\.\d+)$/;
  var QTY = /^(\d+(\.\d*)?|\.\d+)$/;
  var COST = /^\d{1,12}$/;
  var MAX_ROWS = 600;

  function latin(s) {
    return String(s == null ? '' : s)
      .replace(/[۰-۹]/g, function (d) { return FA.indexOf(d); })
      .replace(/[٠-٩]/g, function (d) { return AR.indexOf(d); });
  }
  function plain(s) { return latin(s).trim().replace(/[,٬ ]/g, '').replace(/٫/g, '.'); }
  function normName(s) {   // هم‌منطق normalize_item_name
    return latin(s).replace(/\u064a/g, '\u06cc').replace(/\u0643/g, '\u06a9').replace(/\u200c/g, ' ')
      .split(/\s+/).filter(Boolean).join(' ').toLowerCase();
  }

  function parse(mode, text, items) {
    var byName = Object.create(null), seen = Object.create(null);
    var rows = [], problems = [], first = true;
    items.forEach(function (it) {
      var key = normName(it.name);
      (byName[key] = byName[key] || []).push(it);
    });
    String(text || '').split(/\r\n|\r|\n/).forEach(function (line, index) {
      if (!line.trim()) return;
      var cells = line.split('\t').map(function (c) { return c.trim(); });
      var isFirst = first;
      first = false;
      function bad(message) { problems.push({ row: index + 1, text: message }); }
      if (isFirst && cells.length > 1 && cells[1] !== '' && !NUMBER.test(plain(cells[1]))) {
        if (normName(cells[0]) !== normName('نام کالا')) bad('سطر اول مقدار غیرعددی دارد و سرستون حساب می‌شود.');
        return;
      }
      var found = byName[normName(cells[0])];
      if (!found) return bad('کالایی با نام «' + cells[0] + '» پیدا نشد.');
      if (found.length > 1) return bad('چند کالا با نام «' + cells[0] + '» هست.');
      var item = found[0];
      if (seen[item.id]) return bad('«' + item.name + '» تکراری است.');
      seen[item.id] = true;
      var qty = plain(cells[1]);
      if (qty && !QTY.test(qty)) return bad('مقدار «' + cells[1] + '» عدد نامنفی نیست.');
      var row = { id: item.id, qty: qty };
      if (mode === 'opening') {
        var cost = plain(cells[2]);
        if (cost && !COST.test(cost)) return bad('بهای واحد «' + cells[2] + '» باید عدد صحیح تا ۱۲ رقم باشد.');
        row.cost = cost;
      }
      rows.push(row);
    });
    if (rows.length > MAX_ROWS) problems.push({ row: null, text: 'حداکثر ۶۰۰ ردیف را می‌توان یک‌جا ثبت کرد.' });
    return { rows: rows, problems: problems };
  }

  function serialize(mode, rows, byId) {
    return rows.map(function (r) {
      var item = byId[parseInt(r.id, 10)];
      var cells = [item ? item.name : '', plain(r.qty)];
      if (mode === 'opening') cells.push(plain(r.cost));
      return cells.join('\t');
    }).join('\n');
  }

  window.fbBulkText = { parse: parse, serialize: serialize };

  var form = document.querySelector('[data-bulk-entry]');
  if (!form || !window.fbLineEditor) return;

  var mode = form.dataset.mode;
  var textarea = form.querySelector('textarea[name="pasted"]');
  var pasteBox = form.querySelector('[data-paste-box]');
  var tableBox = form.querySelector('[data-table-box]');
  var mount = form.querySelector('[data-table-mount]');
  var message = form.querySelector('[data-table-message]');
  var messageBody = form.querySelector('[data-table-message-body]');
  var items = JSON.parse(document.getElementById('bulk-items-data').textContent || '[]');
  var byId = {};
  items.forEach(function (i) { byId[i.id] = i; });
  var nf = new Intl.NumberFormat('fa-IR', { maximumFractionDigits: 4 });
  var num = window.fbLineEditor.num;
  var current = [], counts = {};

  function itemOf(d) { return byId[parseInt(d.id, 10)]; }
  function filled(v) { return String(v == null ? '' : v).trim() !== ''; }

  function say(lines) {
    messageBody.textContent = '';
    lines.forEach(function (text) {
      var p = document.createElement('p');
      p.textContent = text;
      messageBody.appendChild(p);
    });
    message.classList.toggle('hidden', !lines.length);
  }

  function columns() {
    var picker = { key: 'id', type: 'picker', label: 'کالا', items: items,
                   placeholder: 'جستجوی کالا...', cls: 'flex-1 min-w-48' };
    if (mode === 'opening') {
      return [picker,
        { key: 'qty', type: 'number', label: 'مقدار', cls: 'w-28' },
        { key: 'cost', type: 'money', label: 'بهای واحد (تومان)', cls: 'w-44' }];
    }
    return [picker,
      { key: 'stock', type: 'readonly', label: 'موجودی سیستم', cls: 'w-32',
        compute: function (d) {
          var it = itemOf(d);
          return it ? nf.format(parseFloat(it.stock)) + ' ' + it.unit : '—';
        } },
      { key: 'qty', type: 'number', label: 'مقدار شمارش‌شده', cls: 'w-32' },
      { key: 'diff', type: 'readonly', label: 'اختلاف', cls: 'w-28',
        compute: function (d) {
          var it = itemOf(d);
          if (!it || !filled(d.qty)) return '—';
          var diff = Math.round((num(d.qty) - parseFloat(it.stock)) * 10000) / 10000;
          return (diff > 0 ? '+' : '') + nf.format(diff);
        } }];
  }

  function footer(d) {
    var it = itemOf(d), hasValue = filled(d.qty) || filled(d.cost);
    if (!it) return hasValue ? { tone: 'warning', text: 'برای این ردیف کالا انتخاب کنید.' } : '';
    if (counts[it.id] > 1) return { tone: 'warning', text: 'این کالا در دو ردیف آمده است.' };
    if (it.manufactured && hasValue) return { tone: 'warning', text: 'کالای ساختنی موجودی ندارد و ثبت نمی‌شود.' };
    return '';
  }

  function build(rows) {
    var ready = false;
    mount.textContent = '';
    window.fbLineEditor({
      mount: mount,
      hidden: document.createElement('input'),
      initial: rows,
      addLabel: 'افزودن کالا',
      emptyText: 'ردیفی وارد نشده.',
      columns: columns(),
      footer: footer,
      prepare: function (data) {
        counts = {};
        data.forEach(function (r) { if (r.id) counts[r.id] = (counts[r.id] || 0) + 1; });
      },
      onChange: function (data) {
        current = data;
        // بازکردن جدول متن را دست نمی‌زند، وگرنه digest پیش‌نمایش می‌شکند
        if (ready) textarea.value = serialize(mode, data, byId);
      }
    });
    ready = true;
  }

  function openTable() {
    var parsed = parse(mode, textarea.value, items);
    if (parsed.problems.length) {
      var lines = ['این فهرست در جدول باز نمی‌شود؛ متن دست‌نخورده ماند. اول این موارد را در متن اصلاح کنید:'];
      parsed.problems.slice(0, 10).forEach(function (p) {
        lines.push(p.row ? 'سطر ' + nf.format(p.row) + ': ' + p.text : p.text);
      });
      if (parsed.problems.length > 10) lines.push('و ' + nf.format(parsed.problems.length - 10) + ' مورد دیگر.');
      say(lines);
      return false;
    }
    say([]);
    build(parsed.rows);
    return true;
  }

  function apply(table) {
    pasteBox.classList.toggle('hidden', table);
    tableBox.classList.toggle('hidden', !table);
    if (!table) mount.textContent = '';
  }
  function choose(value) {
    if (value === 'table' && openTable()) { apply(true); return; }
    if (value !== 'table') say([]);
    form.querySelector('input[name="entry_mode"][value="paste"]').checked = true;
    apply(false);
  }

  form.querySelectorAll('input[name="entry_mode"]').forEach(function (radio) {
    radio.addEventListener('change', function () { if (radio.checked) choose(radio.value); });
  });
  form.addEventListener('submit', function (e) {
    if (tableBox.classList.contains('hidden')) return;
    var seen = {}, problem = '';
    current.forEach(function (r) {
      if (!r.id) problem = 'ردیفی مقدار دارد ولی کالا ندارد؛ کالا را انتخاب کنید یا ردیف را حذف کنید.';
      else if (seen[r.id]) problem = 'یک کالا در دو ردیف آمده؛ یکی را حذف کنید.';
      seen[r.id] = true;
    });
    if (!problem) return;
    e.preventDefault();
    say([problem]);
    message.scrollIntoView({ block: 'nearest' });
  });

  if (form.querySelector('input[name="entry_mode"][value="table"]').checked) choose('table');
})();
