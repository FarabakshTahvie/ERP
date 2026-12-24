(function () {
  // فرم‌های کوچک با fetch؛ بعد از موفقیت صفحه تازه می‌شود
  function showError(f, text) {
    var err = f.querySelector('[data-form-error]');
    if (!err) {
      if (!text) return;
      err = document.createElement('p');
      err.className = 'fb-error';
      err.setAttribute('role', 'alert');
      err.setAttribute('data-form-error', '');
      f.appendChild(err);
    }
    err.textContent = text || '';
    err.classList.toggle('hidden', !text);
  }

  function sendOps(f) {
    var b = f.querySelector('button[type=submit]');
    showError(f, '');
    if (b) b.disabled = true;
    window.fbSend(f.action, new FormData(f), window.FB_CSRF).then(function (res) {
      if (b) b.disabled = false;
      if (res.ok) { window.location.reload(); return; }
      showError(f, res.error || 'ثبت نشد.');
    });
  }

  document.addEventListener('submit', function (e) {
    var f = e.target.closest('[data-ops-form]'); if (!f) return;
    e.preventDefault();
    if (!f.dataset.confirm) { sendOps(f); return; }
    window.fbConfirm({ title: 'تأیید', body: f.dataset.confirm }).then(function (yes) { if (yes) sendOps(f); });
  });

  window.fbOpsPickers = function (items) {
    document.querySelectorAll('[data-item-picker]').forEach(function (m) {
      var hid = m.parentElement.querySelector('input[name=item_id]');
      var p = window.fbItemPicker({ items: items, ariaLabel: 'انتخاب کالا', onSelect: function (it) { hid.value = it ? it.id : ''; } });
      m.appendChild(p.el);
    });
  };
})();
