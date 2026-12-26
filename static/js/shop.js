// فروشگاه عمومی: منوی دسته‌بندی و سبد خرید. فقط در /products/ و /products/<id>/ بارگذاری می‌شود.
(function () {
  'use strict';

  /* ---------- منوی دسته‌بندی ---------- */
  var nav = document.querySelector('[data-cat-nav]');

  function closeAll(except) {
    if (!nav) return;
    nav.querySelectorAll('[data-cat-item].is-open').forEach(function (li) {
      if (li === except) return;
      li.classList.remove('is-open');
      var b = li.querySelector('[data-cat-open]');
      if (b) b.setAttribute('aria-expanded', 'false');
    });
  }
  function place(li) {   // پنلی که از لبه‌ی چپ بیرون می‌زند برعکس باز می‌شود
    var panel = li.querySelector('.fb-cat-panel');
    if (!panel) return;
    panel.classList.remove('is-flip');
    var rect = panel.getBoundingClientRect();
    if (rect.width && rect.left < 8) panel.classList.add('is-flip');
  }
  if (nav) {
    nav.querySelectorAll('[data-cat-item]').forEach(function (li) {
      li.addEventListener('pointerenter', function () { place(li); });
    });
    document.addEventListener('click', function (e) {
      if (!e.target.closest) return;
      var toggle = e.target.closest('[data-cat-toggle]');
      if (toggle) {
        toggle.setAttribute('aria-expanded', String(nav.classList.toggle('is-expanded')));
        return;
      }
      var more = e.target.closest('[data-cat-open]');
      if (more) {
        var li = more.closest('[data-cat-item]');
        var on = !li.classList.contains('is-open');
        closeAll(li);
        li.classList.toggle('is-open', on);
        more.setAttribute('aria-expanded', String(on));
        if (on) place(li);
        return;
      }
      if (!e.target.closest('[data-cat-item]')) closeAll();
    });
    document.addEventListener('keydown', function (e) {
      if (e.key !== 'Escape') return;
      closeAll();
      // پنل با فوکوس کیبورد هم باز می‌ماند؛ فوکوس برداشته می‌شود تا بسته شود
      if (nav.contains(document.activeElement)) document.activeElement.blur();
    });
  }

  /* ---------- سبد خرید ---------- */
  var bar = document.getElementById('fb-cart');
  var dialog = document.getElementById('fb-cart-dialog');
  var form = document.getElementById('fb-cart-form');
  if (!bar || !dialog || !form) return;
  var panel = bar.querySelector('[data-cart-panel]');
  var panelLines = bar.querySelector('[data-cart-panel-lines]');
  var expandBtn = bar.querySelector('[data-cart-expand]');
  var expandIcon = expandBtn ? expandBtn.querySelector('svg') : null;
  var productsUrl = bar.getAttribute('data-products-url') || '';

  var KEY = 'fb_cart_v1', MAX_QTY = 999, MAX_LINES = 50;
  var storage = null, memory = [];
  try {
    window.localStorage.setItem(KEY + ':probe', '1');
    window.localStorage.removeItem(KEY + ':probe');
    storage = window.localStorage;
  } catch (e) {}

  var nf = new Intl.NumberFormat('fa-IR');
  function money(n) { return nf.format(n).replace(/٬/g, ','); }
  function valid(x) {
    return !!x && Number.isInteger(x.id) && x.id > 0 && Number.isInteger(x.qty) && x.qty > 0 && typeof x.name === 'string';
  }
  function load() {
    var raw = memory;
    if (storage) {
      try { raw = JSON.parse(storage.getItem(KEY) || '[]'); } catch (e) { raw = []; }
    }
    return Array.isArray(raw) ? raw.filter(valid).slice(0, MAX_LINES) : [];
  }
  function save(items) {
    memory = items;
    if (storage) { try { storage.setItem(KEY, JSON.stringify(items)); } catch (e) {} }
  }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function fromControl(c) {
    var price = parseInt(c.getAttribute('data-price'), 10);
    return {
      id: parseInt(c.getAttribute('data-cart-id'), 10),
      name: c.getAttribute('data-name') || '',
      unit: c.getAttribute('data-unit') || '',
      price: price > 0 ? price : null
    };
  }
  function find(items, id) {
    for (var i = 0; i < items.length; i++) if (items[i].id === id) return i;
    return -1;
  }
  function setQty(id, qty, info) {
    var items = load(), i = find(items, id);
    qty = Math.max(0, Math.min(MAX_QTY, qty));
    if (i === -1) {
      if (!qty || !info || items.length >= MAX_LINES) return;
      items.push({ id: id, name: info.name, unit: info.unit, price: info.price, qty: qty });
    } else if (!qty) {
      items.splice(i, 1);
    } else {
      items[i].qty = qty;
    }
    save(items);
    render();
  }
  function totalText(total, unpriced) {
    if (!total) return 'قیمت پس از تماس';
    return 'برآورد: ' + money(total) + ' تومان' + (unpriced ? ' + اقلام بدون قیمت' : '');
  }
  function stepButton(label, attr, aria) {
    var b = el('button', 'btn btn-ghost btn-xs btn-square', label);
    b.type = 'button';
    b.setAttribute(attr, '');
    b.setAttribute('aria-label', aria);
    return b;
  }
  function nextParam() {
    var params = new URLSearchParams(window.location.search);
    params.delete('next');
    var q = params.toString();
    return encodeURIComponent(window.location.pathname + (q ? '?' + q : ''));
  }
  function setPanelOpen(open) {
    if (!panel || !expandBtn) return;
    panel.classList.toggle('hidden', !open);
    expandBtn.setAttribute('aria-expanded', String(open));
    expandBtn.setAttribute('aria-label', open ? 'بستن محصولات سبد' : 'دیدن محصولات سبد');
    if (expandIcon) expandIcon.classList.toggle('rotate-180', !open);
  }
  function renderLines(box, items, linkNames) {
    if (!box) return;
    var next = linkNames && productsUrl ? nextParam() : '';
    box.textContent = '';
    items.forEach(function (x) {
      var row = el('div', 'fb-inset flex items-center justify-between gap-2');
      var info = el('div', 'flex flex-col min-w-0');
      if (linkNames && productsUrl) {
        var link = el('a', 'text-sm font-semibold break-words link link-hover', x.name);
        link.href = productsUrl + x.id + '/?next=' + next;
        info.appendChild(link);
      } else {
        info.appendChild(el('span', 'text-sm font-semibold break-words', x.name));
      }
      info.appendChild(el('span', 'text-xs fb-muted',
        x.price ? money(x.price) + ' تومان' + (x.unit ? ' / ' + x.unit : '') : 'قیمت پس از تماس'));
      var step = el('span', 'fb-stepper');
      step.dir = 'rtl';
      step.setAttribute('data-cart-line', x.id);
      step.appendChild(stepButton('+', 'data-cart-inc', 'افزودن یک واحد'));
      step.appendChild(el('span', 'fb-stepper-qty', nf.format(x.qty)));
      step.appendChild(stepButton('−', 'data-cart-dec', 'کم‌کردن یک واحد'));
      row.appendChild(info);
      row.appendChild(step);
      box.appendChild(row);
    });
  }
  function render() {
    var items = load(), units = 0, total = 0, unpriced = 0;
    items.forEach(function (x) {
      units += x.qty;
      if (x.price) total += x.price * x.qty; else unpriced += 1;
    });
    document.querySelectorAll('[data-cart-control]').forEach(function (c) {
      var i = find(items, parseInt(c.getAttribute('data-cart-id'), 10));
      c.querySelector('[data-cart-add]').classList.toggle('hidden', i !== -1);
      c.querySelector('[data-cart-stepper]').classList.toggle('hidden', i === -1);
      c.querySelector('[data-cart-qty]').textContent = nf.format(i === -1 ? 0 : items[i].qty);
    });
    bar.classList.toggle('hidden', !items.length);
    if (!items.length) setPanelOpen(false);
    bar.querySelector('[data-cart-count]').textContent = nf.format(items.length) + ' قلم · ' + nf.format(units) + ' واحد';
    bar.querySelector('[data-cart-total]').textContent = totalText(total, unpriced);
    dialog.querySelector('[data-cart-grand]').textContent = items.length ? totalText(total, unpriced) : 'سبد خالی است.';

    var panelScroll = panel ? panel.scrollTop : 0;
    var active = document.activeElement;
    var focusLine = null, focusAttr = null;
    if (panel && active && panel.contains(active)) {
      var lineHost = active.closest && active.closest('[data-cart-line]');
      if (lineHost) {
        focusLine = lineHost.getAttribute('data-cart-line');
        focusAttr = active.hasAttribute('data-cart-inc') ? 'data-cart-inc'
          : (active.hasAttribute('data-cart-dec') ? 'data-cart-dec' : null);
      }
    }
    renderLines(dialog.querySelector('[data-cart-lines]'), items, false);
    renderLines(panelLines, items, true);
    if (panel) {
      panel.scrollTop = panelScroll;
      if (focusLine && focusAttr) {
        var targetLine = panel.querySelector('[data-cart-line="' + focusLine + '"]');
        var targetBtn = targetLine ? targetLine.querySelector('[' + focusAttr + ']') : null;
        if (targetBtn) {
          targetBtn.focus({ preventScroll: true });
        } else if (expandBtn && !panel.classList.contains('hidden')) {
          expandBtn.focus({ preventScroll: true });
        }
      }
    }
  }
  function pane(name) {
    dialog.querySelectorAll('[data-cart-pane]').forEach(function (p) {
      p.classList.toggle('hidden', p.getAttribute('data-cart-pane') !== name);
    });
  }
  function fail(text) {
    var box = form.querySelector('[data-cart-error]');
    box.textContent = text || '';
    box.classList.toggle('hidden', !text);
  }

  document.addEventListener('click', function (e) {
    if (!e.target.closest) return;
    var add = e.target.closest('[data-cart-add]');
    if (add) {
      var info = fromControl(add.closest('[data-cart-control]'));
      setQty(info.id, 1, info);
      return;
    }
    var step = e.target.closest('[data-cart-inc], [data-cart-dec]');
    if (step) {
      var host = step.closest('[data-cart-control], [data-cart-line]');
      var control = host.hasAttribute('data-cart-control');
      var id = parseInt(host.getAttribute(control ? 'data-cart-id' : 'data-cart-line'), 10);
      var items = load(), i = find(items, id);
      var delta = step.hasAttribute('data-cart-inc') ? 1 : -1;
      setQty(id, (i === -1 ? 0 : items[i].qty) + delta, control ? fromControl(host) : null);
      return;
    }
    if (e.target.closest('[data-cart-expand]')) {
      setPanelOpen(panel.classList.contains('hidden'));
      return;
    }
    if (e.target.closest('[data-cart-checkout]')) {
      setPanelOpen(false);
      fail('');
      pane('form');
      if (!dialog.open) dialog.showModal();
      return;
    }
    if (e.target.closest('[data-cart-close]')) dialog.close();
  });

  document.addEventListener('keydown', function (e) {
    if (e.key !== 'Escape' || !panel || panel.classList.contains('hidden')) return;
    setPanelOpen(false);
    if (expandBtn) expandBtn.focus();
  });

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    var items = load();
    if (!items.length) { fail('سبد خرید خالی است.'); return; }
    var button = form.querySelector('[type="submit"]');
    button.disabled = true;
    fail('');
    fetch(form.getAttribute('action'), {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': window.FB_CSRF || '' },
      body: JSON.stringify({
        name: form.elements['name'].value,
        phone: form.elements['phone'].value,
        fb_hp: form.elements['fb_hp'].value,
        lines: items.map(function (x) { return { id: x.id, qty: x.qty }; })
      })
    }).then(function (r) { return r.json(); }).then(function (res) {
      button.disabled = false;
      if (res.ok) {
        save([]);
        render();
        dialog.querySelector('[data-cart-number]').textContent = res.number;
        pane('done');
        return;
      }
      if (res.unavailable) {
        save(load().filter(function (x) { return res.unavailable.indexOf(x.id) === -1; }));
        render();
      }
      fail(res.error || 'ثبت سفارش انجام نشد.');
    }).catch(function () {
      button.disabled = false;
      fail('ثبت انجام نشد؛ صفحه را تازه کنید و دوباره تلاش کنید.');
    });
  });

  window.addEventListener('storage', function (e) { if (e.key === KEY) render(); });
  window.addEventListener('pageshow', render);

  // نام و قیمت کالای همین صفحه در سبد تازه می‌شود
  var stored = load();
  document.querySelectorAll('[data-cart-control]').forEach(function (c) {
    var info = fromControl(c), i = find(stored, info.id);
    if (i !== -1) { stored[i].name = info.name; stored[i].unit = info.unit; stored[i].price = info.price; }
  });
  save(stored);
  render();
})();
