// فرم داخل پنجره: <form method="post" data-fb-dialog-form>
// پاسخ سرور {ok, redirect} یا {ok:false, error} است (utils/form_response.py).
// هیچ ورودی (حتی فایل) پاک نمی‌شود. تنها مالک submit این فرم‌ها همین فایل است.
(function () {
  var FA = '۰۱۲۳۴۵۶۷۸۹';
  var LOST = 'اتصال قطع شد. پیش از تلاش دوباره صفحه را تازه کنید و ببینید ثبت شده یا نه.';
  function fa(n) { return String(n).replace(/\d/g, function (d) { return FA[d]; }); }

  function say(form, text) {
    var box = form.querySelector('[data-fb-dialog-error]');
    if (!box) {
      if (!text) return;
      box = document.createElement('p');
      box.className = 'fb-error';
      box.setAttribute('role', 'alert');
      box.setAttribute('data-fb-dialog-error', '');
      form.appendChild(box);
    }
    box.textContent = text || '';
    box.classList.toggle('hidden', !text);
    if (text) box.scrollIntoView({ block: 'nearest' });
  }

  function buttonsOf(form) {
    var host = form.closest('dialog') || form;
    var out = Array.prototype.slice.call(host.querySelectorAll('button'));
    Array.prototype.forEach.call(form.elements, function (el) {
      if (el.tagName === 'BUTTON' && out.indexOf(el) === -1) out.push(el);
    });
    return out;
  }
  function lock(form) {
    form._fbLocked = buttonsOf(form).filter(function (b) { return !b.disabled; });
    form._fbLocked.forEach(function (b) { b.disabled = true; });
    form._fbBusy = true;
    form.setAttribute('aria-busy', 'true');
  }
  function unlock(form) {
    (form._fbLocked || []).forEach(function (b) { b.disabled = false; });
    form._fbLocked = [];
    form._fbBusy = false;
    form.removeAttribute('aria-busy');
  }
  function fail(form, text) {
    unlock(form);
    var dlg = form.closest('dialog');
    if (dlg && !dlg.open) dlg.showModal();   // اگر وسط ارسال بسته شده، خطا گم نشود
    say(form, text);
  }

  function go(redirect) {
    var target = new URL(redirect || window.location.href, window.location.href);
    if (target.origin !== window.location.origin) { window.location.reload(); return; }
    if (target.pathname === window.location.pathname && target.search === window.location.search) {
      if (target.hash) window.location.hash = target.hash;
      window.location.reload();
      return;
    }
    window.location.assign(target.href);
  }

  function statusText(status) {
    if (status === 413) return 'حجم فایل‌ها بیشتر از ۲۵ مگابایت است.';
    if (status === 403) return 'اجازه‌ی این کار را ندارید یا نشست شما تمام شده؛ صفحه را تازه کنید.';
    if (status === 404) return 'این مورد پیدا نشد؛ صفحه را تازه کنید.';
    return 'پاسخ سرور خوانده نشد (کد ' + fa(status) + '). پیش از تلاش دوباره صفحه را تازه کنید و ببینید ثبت شده یا نه.';
  }

  function handle(form, status, text) {
    var res = null;
    try { res = JSON.parse(text); } catch (err) {}
    if (res && res.ok === true) { go(res.redirect); return; }   // قفل تا عوض‌شدن صفحه می‌ماند
    if (res && res.ok === false) { fail(form, res.error || 'ثبت نشد.'); return; }
    fail(form, statusText(status));
  }

  window.addEventListener('submit', function (e) {
    var form = e.target;
    if (e.defaultPrevented || !form || !form.hasAttribute || !form.hasAttribute('data-fb-dialog-form')) return;
    e.preventDefault();
    if (form._fbBusy) return;

    // form.action وقتی فیلدی به نام action هست اشتباه می‌شود
    var url = form.getAttribute('action') || window.location.href;
    var submitter = e.submitter || null;
    var data;
    try { data = new FormData(form, submitter || undefined); } catch (err) { data = new FormData(form); }
    if (submitter && submitter.name && !data.has(submitter.name)) data.append(submitter.name, submitter.value);

    var up = window.fbUpload;
    var files = up && form.hasAttribute('data-upload-progress') ? up.filesOf(form) : [];
    var total = files.reduce(function (sum, f) { return sum + f.size; }, 0);
    if (total && total > up.maxBytes) { say(form, 'حجم فایل‌ها بیشتر از ۲۵ مگابایت است.'); return; }

    say(form, '');
    lock(form);
    if (total) {
      up.start(form, submitter, files, total, {
        headers: { 'X-FB-Dialog': '1' },
        onResponse: function (status, text) { handle(form, status, text); },
        onFail: function (msg) { fail(form, msg); }
      });
      return;
    }
    fetch(url, {
      method: 'POST', body: data, credentials: 'same-origin',
      headers: { 'X-FB-Dialog': '1', 'X-CSRFToken': window.FB_CSRF || '' }
    }).then(function (r) {
      return r.text().then(function (text) { handle(form, r.status, text); });
    }).catch(function () { fail(form, LOST); });
  });

  window.addEventListener('pageshow', function (e) {
    if (!e.persisted) return;
    document.querySelectorAll('form[data-fb-dialog-form]').forEach(function (f) { if (f._fbBusy) unlock(f); });
  });
})();
