// جستجوی در لحظه‌ی جدول مشترک (utils/partials/generic_table.html). همه‌ی شنونده‌ها تفویضی‌اند.
// درخواست را خود htmx می‌فرستد. کادر جستجو عوض نمی‌شود: فقط #<container>-results و فرم مودال‌ها.
(function () {
  'use strict';

  var INPUT = 'input[data-fb-live-search]';
  var REGION = '.fb-table-region';
  var DROPS_SEARCH = '[data-fb-search-clear], [data-fb-chip="search"], [data-fb-clear-all]';
  var MIN_CHARS = 2;
  var DELAY = 350;
  var timers = new WeakMap();

  function isInput(node) { return !!(node && node.matches && node.matches(INPUT)); }
  function queryOf(input) { return input.value.trim(); }

  // htmx 1.9: آبجکت ساده؛ htmx 2: پوشش روی FormData با متد set
  function setParam(params, name, value) {
    if (typeof params.set === 'function') params.set(name, value);
    else params[name] = value;
  }

  function clearTimer(input) {
    window.clearTimeout(timers.get(input));
    timers.delete(input);
  }

  function stop(input) {
    clearTimer(input);
    if (window.htmx) window.htmx.trigger(input, 'htmx:abort');
  }

  function showError(input, visible) {
    var region = input.closest(REGION);
    var box = region && region.querySelector('[data-fb-search-error]');
    if (box) box.classList.toggle('hidden', !visible);
  }

  function syncClear(input) {
    var form = input.closest('form');
    var clear = form && form.querySelector('[data-fb-search-clear]');
    var filled = input.value !== '';
    if (clear) clear.classList.toggle('hidden', !filled);
    input.classList.toggle('pl-20', filled);
    input.classList.toggle('pl-11', !filled);
  }

  function send(input, explicit) {
    clearTimer(input);
    if (!window.htmx || !input.isConnected) return;
    var query = queryOf(input);
    if (!explicit && query.length > 0 && query.length < MIN_CHARS) return;
    if (query === input.getAttribute('data-fb-sent')) return;
    input.setAttribute('data-fb-sent', query);
    showError(input, false);
    window.htmx.trigger(input, 'fbsearch');   // hx-sync="this:replace" درخواست قبلی را لغو می‌کند
  }

  function failed(input) {
    input.removeAttribute('data-fb-sent');    // همان عبارت دوباره قابل ارسال است
    showError(input, true);
  }

  document.addEventListener('input', function (e) {
    var input = e.target;
    if (!isInput(input)) return;
    syncClear(input);
    clearTimer(input);
    timers.set(input, window.setTimeout(function () { send(input, false); }, DELAY));
  });

  // Enter، کلید جستجوی موبایل و دکمه‌ی جستجو؛ capture تا پیش از htmx روی فرم اجرا شود
  document.addEventListener('submit', function (e) {
    var form = e.target;
    var input = form && form.querySelector ? form.querySelector(INPUT) : null;
    if (!input || !window.htmx) return;
    e.preventDefault();
    e.stopPropagation();
    send(input, true);
  }, true);

  // سورت، صفحه‌بندی، چیپ و مودال‌ها متن فعلی کادر را می‌برند تا حرف تایپ‌شده گم نشود
  document.addEventListener('htmx:configRequest', function (e) {
    var elt = e.detail.elt;
    if (!elt || !elt.matches || isInput(elt)) return;
    if (elt.matches('[role="tab"]')) {   // جستجوی نیمه‌کاره‌ی تب قبلی آدرس را برنگرداند
      document.querySelectorAll(INPUT).forEach(stop);
      return;
    }
    var region = elt.closest(REGION);
    var input = region && region.querySelector(INPUT);
    if (!input) return;
    stop(input);
    if (elt.closest(DROPS_SEARCH)) return;
    var query = queryOf(input);
    if (query.length === 1) return;
    var url = new URL(e.detail.path, window.location.href);
    url.searchParams.delete(input.name);
    var results = region.querySelector('[data-fb-query]');
    if (results && results.getAttribute('data-fb-query') !== query) {
      var pageName = input.getAttribute('data-fb-page-param');
      url.searchParams.delete(pageName);
      setParam(e.detail.parameters, pageName, '1');
    }
    e.detail.path = url.pathname + url.search;
    setParam(e.detail.parameters, input.name, query);
  });

  // مثلاً صفحه‌ی ورود بعد از تمام‌شدن نشست: نتایج فعلی پاک نشود
  document.addEventListener('htmx:beforeSwap', function (e) {
    var config = e.detail.requestConfig;
    var input = config && config.elt;
    if (!isInput(input) || !e.detail.shouldSwap) return;
    if (e.detail.xhr.responseText.indexOf('id="' + e.detail.target.id + '"') !== -1) return;
    e.detail.shouldSwap = false;
    failed(input);
  });

  function onError(e) {
    var input = e.detail && e.detail.elt;
    if (isInput(input)) failed(input);
  }
  document.addEventListener('htmx:responseError', onError);
  document.addEventListener('htmx:sendError', onError);
})();