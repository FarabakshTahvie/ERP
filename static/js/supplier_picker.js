// انتخاب تأمین‌کننده در دو حالت. همیشه فقط ورودی‌های یک حالت ارسال می‌شود.
(function () {
  'use strict';
  var root = document.querySelector('[data-supplier-picker]');
  if (!root || !window.fbRemotePicker) return;
  function q(sel) { return root.querySelector(sel); }
  var form = root.closest('form');
  var searchBox = q('[data-supplier-search]'), newBox = q('[data-supplier-new]');
  var hiddenId = q('[data-supplier-id]'), card = q('[data-supplier-card]');
  var phone = q('[data-supplier-phone]'), result = q('[data-supplier-result]');
  var error = q('[data-supplier-error]');
  var mode = root.dataset.mode === 'new' ? 'new' : 'search';
  var initial = null;
  try { initial = JSON.parse(document.getElementById('supplier-selected-data').textContent); } catch (e) {}

  function say(text) {
    error.textContent = text || '';
    error.classList.toggle('hidden', !text);
  }
  function show(item) {
    hiddenId.value = item ? item.id : '';
    hiddenId.disabled = !item;
    card.classList.toggle('hidden', !item);
    if (!item) return;
    q('[data-supplier-name]').textContent = item.name;
    q('[data-supplier-roles]').textContent = item.roles;
    q('[data-supplier-note]').classList.toggle('hidden', !!item.is_supplier);
    say('');
  }

  var picker = window.fbRemotePicker({
    url: root.dataset.searchUrl, multi: false, initialItem: initial,
    placeholder: 'نام، برند یا شماره...', ariaLabel: 'جستجوی تأمین‌کننده', onSelect: show
  });
  q('[data-supplier-mount]').appendChild(picker);
  var input = picker.querySelector('input[type="text"]');
  input.id = 'supplier-search-input';

  function syncBrand() {
    var checked = result.querySelector('input[name="supplier_entity_type"]:checked');
    var brand = result.querySelector('input[name="supplier_brand_name"]');
    if (brand) brand.classList.toggle('hidden', !checked || checked.value !== 'company');
  }
  function apply() {
    searchBox.classList.toggle('hidden', mode !== 'search');
    newBox.classList.toggle('hidden', mode !== 'new');
    phone.disabled = mode !== 'new';
  }
  function switchTo(next) {
    mode = next;
    say('');
    if (next === 'new') {
      picker.fbClear();
      show(null);
    } else {
      phone.value = '';
      result.textContent = '';
    }
    apply();
    (next === 'new' ? phone : input).focus();
  }

  q('[data-supplier-to-new]').addEventListener('click', function () { switchTo('new'); });
  q('[data-supplier-to-search]').addEventListener('click', function () { switchTo('search'); });
  result.addEventListener('change', syncBrand);
  document.body.addEventListener('htmx:afterSwap', function (e) {
    if (!e.detail || e.detail.target !== result) return;
    if (mode !== 'new') { result.textContent = ''; return; }   // پاسخ دیررسیده بعد از تغییر حالت
    syncBrand();
    say('');
  });

  form.addEventListener('submit', function (e) {
    var required = root.dataset.required === '1', message = '';
    if (mode === 'search') {
      if (!hiddenId.value && input.value.trim()) {
        message = required ? 'تأمین‌کننده را از فهرست انتخاب کنید.'
          : 'تأمین‌کننده را از فهرست انتخاب کنید یا کادر را خالی کنید.';
      } else if (!hiddenId.value && required) {
        message = 'ابتدا تأمین‌کننده را انتخاب کنید.';
      }
    } else if (required && !result.querySelector('input[name="supplier_party_id"], input[name="supplier_phone_number"]')) {
      message = 'شماره‌ی تأمین‌کننده‌ی جدید را کامل وارد کنید.';
    }
    if (!message) return;
    e.preventDefault();
    say(message);
    (mode === 'search' ? input : phone).focus();
  });

  show(initial && initial.id ? initial : null);
  apply();
  syncBrand();
})();
