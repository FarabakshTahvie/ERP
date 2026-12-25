// ویرایشگر اقلام خرید. عدد رسمی و اعتبارسنجی فقط در سرور است.
(function () {
  'use strict';
  var mount = document.getElementById('purchase-lines');
  if (!mount || !window.fbLineEditor) return;
  function read(id) {
    try { return JSON.parse(document.getElementById(id).textContent || '[]'); } catch (e) { return []; }
  }
  var items = read('purchase-items-data'), warehouses = read('purchase-warehouses-data');
  var E = window.fbLineEditor, num = E.num, fmt = E.fmt;
  var grand = document.getElementById('purchase-grand-total');

  function filled(v) { return String(v == null ? '' : v).trim() !== ''; }
  function touched(d) { return !!(d.id || filled(d.qty) || filled(d.unit_cost)); }
  function complete(d) { return !!(d.id && d.warehouse_id && num(d.qty) > 0 && num(d.unit_cost) > 0); }
  function total(d) { return num(d.qty) * num(d.unit_cost); }

  var editor = E({
    mount: mount,
    hidden: document.getElementById('lines_json'),
    addLabel: 'افزودن کالا',
    emptyText: 'هنوز ردیفی اضافه نشده.',
    keepEmptyRows: true,
    initial: [{}],
    columns: [
      { key: 'id', type: 'picker', label: 'کالا', items: items, placeholder: 'جستجوی کالا...', cls: 'flex-1 min-w-48' },
      { key: 'warehouse_id', type: 'select', label: 'انبار', cls: 'w-36',
        options: warehouses.map(function (w) { return [String(w.id), w.name]; }) },
      { key: 'qty', type: 'number', label: 'مقدار', cls: 'w-24' },
      { key: 'unit_cost', type: 'money', label: 'بهای واحد (تومان)', cls: 'w-40' },
      { key: 'total', type: 'readonly', label: 'جمع ردیف (تومان)', cls: 'w-32',
        compute: function (d) { return fmt(total(d)); } }
    ],
    prepare: function (rows) {   // ردیف دست‌نخورده برای سرور کاملاً خالی باشد
      rows.forEach(function (r) { if (!touched(r)) r.warehouse_id = ''; });
    },
    footer: function (d) {
      return touched(d) && !complete(d)
        ? { tone: 'warning', text: 'کالا، انبار، مقدار و بهای واحد را وارد کنید؛ ردیف ناقص ثبت نمی‌شود.' }
        : '';
    },
    onChange: function (rows) {
      var sum = 0;
      rows.forEach(function (r) { if (complete(r)) sum += total(r); });
      grand.textContent = fmt(sum);
    }
  });

  document.addEventListener('fb:item-created', function (e) {
    editor.addPickerItem('id', e.detail, { selectEmpty: true });
  });
})();
