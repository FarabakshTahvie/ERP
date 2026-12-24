// پنجره‌ی تأیید مشترک (<dialog id="fb-confirm"> در base.html).
//   window.fbConfirm({title, body, okLabel, danger}) ← Promise<boolean>
//   <form data-fb-confirm="متن" data-fb-confirm-title="..." data-fb-confirm-label="..." data-fb-confirm-danger>
//   ویژگی hx-confirm هم به همین پنجره می‌آید.
(function () {
  var pending = null;             // resolve پرسشِ باز
  var approved = new WeakSet();   // فرمی که همین لحظه تأیید شده و دوباره ارسال می‌شود

  function dialog() { return document.getElementById('fb-confirm'); }
  function part(d, name) { return d.querySelector('[data-fbc="' + name + '"]'); }

  function settle(answer) {
    if (!pending) return;
    var resolve = pending, d = dialog();
    pending = null;
    if (d && d.open) d.close();
    resolve(answer);
  }

  window.fbConfirm = function (opts) {
    var o = opts || {}, d = dialog();
    if (!d || typeof d.showModal !== 'function') return Promise.resolve(false);
    if (pending) return Promise.resolve(false);   // دوبار کلیک: همان پرسش باز کافی است
    var ok = part(d, 'ok');
    part(d, 'title').textContent = o.title || 'تأیید';
    part(d, 'body').textContent = o.body || '';
    ok.textContent = o.okLabel || 'تأیید';
    ok.classList.toggle('btn-primary', !o.danger);
    ok.classList.toggle('btn-soft', !!o.danger);
    ok.classList.toggle('btn-error', !!o.danger);
    return new Promise(function (resolve) {
      pending = resolve;
      d.showModal();
      part(d, 'cancel').focus();   // Enter ناخواسته کار مخرب را تأیید نکند
    });
  };

  document.addEventListener('click', function (e) {
    var b = e.target.closest ? e.target.closest('#fb-confirm [data-fbc]') : null;
    if (!b) return;
    var name = b.getAttribute('data-fbc');
    if (name === 'ok') settle(true);
    else if (name === 'cancel') settle(false);
  });

  // Esc و کلیک روی پس‌زمینه؛ رویداد close حباب نمی‌کند، پس capture
  document.addEventListener('close', function (e) {
    var d = e.target;
    if (d && d.id === 'fb-confirm' && !d.open) settle(false);
  }, true);

  document.addEventListener('submit', function (e) {
    var form = e.target;
    if (!form || !form.hasAttribute || !form.hasAttribute('data-fb-confirm') || approved.has(form)) return;
    e.preventDefault();
    e.stopImmediatePropagation();
    var submitter = e.submitter || null;
    window.fbConfirm({
      title: form.getAttribute('data-fb-confirm-title'),
      body: form.getAttribute('data-fb-confirm'),
      okLabel: form.getAttribute('data-fb-confirm-label'),
      danger: form.hasAttribute('data-fb-confirm-danger')
    }).then(function (yes) {
      if (!yes) return;
      approved.add(form);
      try { form.requestSubmit(submitter); } finally { approved.delete(form); }
    });
  }, true);

  document.addEventListener('htmx:confirm', function (e) {
    var detail = e.detail || {};
    var holder = detail.elt && detail.elt.closest ? detail.elt.closest('[hx-confirm],[data-hx-confirm]') : null;
    if (!holder) return;   // این رویداد برای همه‌ی درخواست‌های htmx می‌آید
    var question = holder.getAttribute('hx-confirm') || holder.getAttribute('data-hx-confirm');
    if (!question || question === 'unset') return;
    e.preventDefault();
    window.fbConfirm({ body: question, danger: holder.hasAttribute('data-fb-confirm-danger') })
      .then(function (yes) { if (yes) detail.issueRequest(true); });
  });
})();
