'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '..', 'static', 'js', 'table_search.js'), 'utf8');
const INPUT = 'input[data-fb-live-search]';

function setup() {
  const listeners = {};
  const timers = new Map();
  const sent = [];
  const state = { now: 0, id: 0, aborts: 0, applied: '' };
  const input = {
    value: '', name: 'nt_q', isConnected: true, classList: { toggle() {} },
    attrs: { 'data-fb-sent': '', 'data-fb-page-param': 'nt_page' },
    matches: (selector) => selector === INPUT,
    closest: (selector) => (selector === 'form' ? form : region),
    getAttribute(name) { return name in this.attrs ? this.attrs[name] : null; },
    setAttribute(name, value) { this.attrs[name] = String(value); },
    removeAttribute(name) { delete this.attrs[name]; },
  };
  const results = { getAttribute: () => state.applied };
  const form = { querySelector: (selector) => (selector === INPUT ? input : null) };
  const region = {
    querySelector(selector) {
      if (selector === INPUT) return input;
      if (selector === '[data-fb-query]') return results;
      return null;
    },
  };
  const window = {
    location: { href: 'http://testserver/page/' },
    setTimeout(fn, ms) { state.id += 1; timers.set(state.id, { fn, at: state.now + ms }); return state.id; },
    clearTimeout(id) { timers.delete(id); },
    htmx: {
      trigger(element, name) {
        if (name === 'fbsearch') sent.push(element.value.trim());
        if (name === 'htmx:abort') state.aborts += 1;
      },
    },
  };
  const document = {
    addEventListener(name, fn) { (listeners[name] = listeners[name] || []).push(fn); },
    querySelectorAll: () => [input],
  };
  vm.runInNewContext(source, { window, document, URL });
  const emit = (name, event) => (listeners[name] || []).forEach((fn) => fn(event));
  return {
    input, sent, state, emit,
    type(value) { input.value = value; emit('input', { target: input }); },
    wait(ms) {
      state.now += ms;
      for (const [id, timer] of [...timers]) {
        if (timer.at <= state.now) { timers.delete(id); timer.fn(); }
      }
    },
    action(clears, detail) {
      const element = {
        matches: () => false,
        closest(selector) {
          if (selector === '.fb-table-region') return region;
          return clears && selector.includes('data-fb-search-clear') ? element : null;
        },
      };
      detail.elt = element;
      emit('htmx:configRequest', { detail });
    },
  };
}

// یک نویسه (حتی با فاصله) درخواست نمی‌سازد
let t = setup();
t.type('آ'); t.wait(1000);
t.type('  آ  '); t.wait(1000);
assert.deepEqual(t.sent, []);

// هر حرف تازه مکث را از نو می‌شمارد
t = setup();
t.type('آل'); t.wait(200); t.type('آلف'); t.wait(200);
assert.deepEqual(t.sent, []);
t.wait(150);
assert.deepEqual(t.sent, ['آلف']);

// مقدار تکراری دوباره نمی‌رود؛ صفر نویسه ریست می‌کند
t = setup();
t.type('آل'); t.wait(350);
t.type('آلف'); t.type('آل'); t.wait(350);
t.type('آ'); t.wait(350);
assert.deepEqual(t.sent, ['آل']);
t.type(''); t.wait(350);
assert.deepEqual(t.sent, ['آل', '']);

// Enter اقدام صریح است
t = setup();
let prevented = false;
t.input.value = 'آ';
t.emit('submit', {
  target: { querySelector: () => t.input },
  preventDefault() { prevented = true; },
  stopPropagation() {},
});
assert.equal(prevented, true);
assert.deepEqual(t.sent, ['آ']);

// سورت پیش از پایان مکث: متن تازه می‌رود و صفحه ۱ می‌شود (htmx 1.9)
t = setup();
t.type('آلفا');
let detail = { path: '/t/?nt_q=old&nt_page=3&nt_sort=user', parameters: {} };
t.action(false, detail);
t.wait(1000);
assert.deepEqual(t.sent, []);
assert.equal(detail.path, '/t/?nt_sort=user');
assert.deepEqual(detail.parameters, { nt_page: '1', nt_q: 'آلفا' });
assert.equal(t.state.aborts, 1);

// × متن کادر را دوباره اضافه نمی‌کند
detail = { path: '/t/?nt_sort=user', parameters: {} };
t.action(true, detail);
assert.equal(detail.path, '/t/?nt_sort=user');
assert.deepEqual(detail.parameters, {});

// htmx 2: parameters متد set دارد
t = setup();
t.type('آلفا');
const stored = new Map();
detail = { path: '/t/', parameters: { set: (key, value) => stored.set(key, value) } };
t.action(false, detail);
assert.deepEqual([...stored], [['nt_page', '1'], ['nt_q', 'آلفا']]);

// بعد از خطا همان عبارت دوباره قابل ارسال است
t = setup();
t.type('آل'); t.wait(350);
t.emit('htmx:responseError', { detail: { elt: t.input } });
t.type('آل'); t.wait(350);
assert.deepEqual(t.sent, ['آل', 'آل']);

// پاسخ بی‌ربط (مثلاً صفحه‌ی ورود) جای نتایج نمی‌نشیند
const swap = {
  detail: {
    shouldSwap: true, requestConfig: { elt: t.input }, target: { id: 'x-results' },
    xhr: { responseText: '<form id="login"></form>' },
  },
};
t.emit('htmx:beforeSwap', swap);
assert.equal(swap.detail.shouldSwap, false);

console.log('table_search: ok');