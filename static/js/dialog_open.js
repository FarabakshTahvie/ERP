// باز و بسته‌کردن پنجره‌ها با data-fb-open / data-fb-close، و بازکردن تب radio از روی hash.
// همه تفویضی‌اند تا بعد از swap در htmx هم کار کنند.
(function () {
  'use strict';

  document.addEventListener('click', function (e) {
    if (!e.target.closest) return;
    var opener = e.target.closest('[data-fb-open]');
    if (opener) {
      var dialog = document.getElementById(opener.getAttribute('data-fb-open'));
      if (!dialog || typeof dialog.showModal !== 'function') return;
      var slot = dialog.querySelector('[data-fb-slot]');
      if (slot) slot.textContent = 'در حال بارگذاری…';
      if (!dialog.open) dialog.showModal();
      return;
    }
    var closer = e.target.closest('[data-fb-close]');
    if (closer) {
      var host = closer.closest('dialog');
      if (host) host.close();
    }
  });

  function failed(e) {
    var target = e.detail && e.detail.target;
    if (target && target.hasAttribute && target.hasAttribute('data-fb-slot')) {
      target.textContent = 'بارگذاری نشد؛ صفحه را تازه کنید.';
    }
  }
  document.addEventListener('htmx:responseError', failed);
  document.addEventListener('htmx:sendError', failed);

  function openFromHash() {
    var key = window.location.hash.slice(1);
    if (!key) return;
    Array.prototype.forEach.call(document.querySelectorAll('input[type="radio"][data-fb-anchor]'), function (radio) {
      if (radio.getAttribute('data-fb-anchor') === key) radio.checked = true;
    });
  }
  window.addEventListener('hashchange', openFromHash);
  openFromHash();
})();
