(function () {
  function readJson(id) {
    var n = document.getElementById(id);
    try { return n ? JSON.parse(n.textContent || '[]') : []; } catch (e) { return []; }
  }
  function say(node, text) { if (node) { node.textContent = text || ''; node.classList.toggle('hidden', !text); } }

  function initSubtasks(form) {
    var mount = form.querySelector('[data-subtasks-mount]'), hidden = form.querySelector('[data-subtasks-hidden]');
    if (!mount || !hidden || !window.fbLineEditor) return;
    window.fbLineEditor({
      mount: mount, hidden: hidden, addLabel: 'افزودن زیروظیفه', emptyText: 'زیروظیفه‌ای ثبت نشده.',
      initial: readJson('task-subtasks-initial'),
      columns: [{ key: 'title', type: 'text', label: '', placeholder: 'عنوان زیروظیفه', cls: 'flex-1 min-w-48' }]
    });
  }

  // هر کاربر یک checkbox دارد؛ انتخاب گروهی فقط تیک می‌زند، پس مقدار تکراری ساخته نمی‌شود.
  function initAssignees(form) {
    var box = form.querySelector('[data-assignee-box]');
    if (!box) return;
    var norm = window.fbNormalizeFa || function (s) { return String(s || '').toLowerCase().trim(); };
    var rows = Array.prototype.slice.call(box.querySelectorAll('[data-assignee]'));
    var index = rows.map(function (r) { return norm(r.dataset.search); });
    var search = box.querySelector('[data-assignee-search]');
    var empty = box.querySelector('[data-assignee-empty]');
    var count = box.querySelector('[data-assignee-count]');
    var err = box.querySelector('[data-assignee-error]');

    function input(r) { return r.querySelector('input[name="assignee_ids"]'); }
    function selected() { return rows.filter(function (r) { return input(r).checked; }).length; }
    function sync() {
      var n = selected();
      count.textContent = n.toLocaleString('fa-IR');
      if (n) err.classList.add('hidden');
    }
    function checkActive(test) {
      rows.forEach(function (r) {
        if (!r.hasAttribute('data-inactive') && test(r)) input(r).checked = true;
      });
      sync();
    }

    search.addEventListener('input', function () {
      var tokens = norm(search.value).split(' ').filter(Boolean);
      var shown = 0;
      rows.forEach(function (r, i) {
        var ok = tokens.every(function (t) { return index[i].indexOf(t) !== -1; });
        r.classList.toggle('hidden', !ok);
        if (ok) shown++;
      });
      empty.classList.toggle('hidden', shown > 0 || !rows.length);
    });
    search.addEventListener('keydown', function (e) { if (e.key === 'Enter') e.preventDefault(); });

    box.addEventListener('click', function (e) {
      if (e.target.closest('[data-assignee-all]')) {
        checkActive(function () { return true; });
      } else if (e.target.closest('[data-assignee-none]')) {
        rows.forEach(function (r) { input(r).checked = false; });
        sync();
      } else {
        var b = e.target.closest('[data-assignee-spec]');
        if (b) checkActive(function (r) { return r.dataset.specs.split(' ').indexOf(b.dataset.assigneeSpec) !== -1; });
      }
    });
    box.addEventListener('change', sync);
    form.addEventListener('submit', function (e) {
      if (!selected()) {
        e.preventDefault();
        err.classList.remove('hidden');
        search.focus();
      }
    });
    sync();
  }

  function initAttachments(form) {
    var err = form.querySelector('[data-attachment-error]');
    form.addEventListener('click', function (e) {
      var b = e.target.closest('[data-attachment-delete]');
      if (!b || !window.fbSend || !window.fbConfirm) return;
      say(err, '');
      window.fbConfirm({ title: 'حذف پیوست', body: 'این پیوست حذف شود؟', okLabel: 'حذف', danger: true }).then(function (yes) {
        if (!yes) return;
        b.disabled = true;
        window.fbSend(b.dataset.url, new FormData(), window.FB_CSRF).then(function (res) {
          if (res.ok) { var row = b.closest('[data-attachment]'); if (row) row.remove(); return; }
          b.disabled = false;
          say(err, res.error || 'حذف انجام نشد.');
        });
      });
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('[data-task-form]').forEach(function (f) { initSubtasks(f); initAssignees(f); initAttachments(f); });
  });
})();
