// Общее состояние редактора и обёртка над API (реальный или мок)
window.ED = {
  DEBUG: new URLSearchParams(location.search).get('debug') === '1',
  USE_MOCK: false,
  DEFAULT_PRODUCT: 'apple-iphone-18-pro-max-256-burgundy',
  tpl: null,        // редактируемый черновик
  isNew: false,
  dirty: false,
  sel: null,        // id выбранного элемента
  errors: [],
  products: [],
  product: null,
  hooks: {},        // события: ED.on('change', fn)
  on(ev, fn) { (this.hooks[ev] = this.hooks[ev] || []).push(fn); },
  emit(ev, ...a) { (this.hooks[ev] || []).forEach((f) => f(...a)); },
};

ED.USE_MOCK = ED.DEBUG && localStorage.getItem('ed_mock') === '1'; // мок только в режиме ?debug=1
ED.LOGIN_MSG = 'Сохранять и импортировать шаблоны можно после входа: кнопка «Войти» вверху справа';

ED.csrf = () => (document.cookie.match(/(?:^|; )csrftoken=([^;]+)/) || [])[1] || '';

ED.api = async function (method, url, body, opts = {}) {
  if (ED.USE_MOCK) return MOCK.request(method, url, body);
  // Django проверяет CSRF у залогиненного пользователя на любом изменяющем запросе
  const init = {method, headers: method === 'GET' ? {} : {'X-CSRFToken': ED.csrf()}};
  if (body instanceof FormData) init.body = body;
  else if (body !== undefined) { init.headers['Content-Type'] = 'application/json'; init.body = JSON.stringify(body); }
  const r = await fetch(url, init);
  if (!r.ok) {
    let data = null;
    try { data = await r.json(); } catch (e) { /* не json */ }
    if (r.status === 401 || r.status === 403) data = {errors: [ED.LOGIN_MSG]};
    throw {status: r.status, data};
  }
  if (opts.blob) return r.blob();
  if (opts.text) return r.text();
  return r.status === 204 ? null : r.json();
};

// Эндпоинты раунда 2 (lint, ai, версии) могут быть ещё не в API: при 404/405 уходим в мок по контракту.
// ED.mocked[feat] показывает, что ответ пришёл от мока.
ED.mocked = {};
ED.absent = {}; // фичи, которых нет в реальном API: повторно не стучимся
ED.soft = async function (feat, method, urls, body, opts = {}) {
  const list = [].concat(urls);
  if (!ED.USE_MOCK && !ED.absent[feat]) {
    for (const u of list) {
      try {
        const r = await ED.api(method, u, body, opts);
        ED.mocked[feat] = false;
        return r;
      } catch (e) {
        if (e.status !== 404 && e.status !== 405) throw e;
      }
    }
    ED.absent[feat] = true;
  }
  // realOnly: мок не связан с реальными данными, лучше честно сказать, что сервиса нет
  if (opts.realOnly && !ED.USE_MOCK) throw {status: 404, unavailable: true};
  ED.mocked[feat] = true;
  return MOCK.request(method, list[0], body);
};

ED.status = function (text, kind) {
  const s = document.getElementById('status');
  s.textContent = text || '';
  s.className = 'status ' + (kind || '');
};

ED.plural = (n, f) => f[n % 10 === 1 && n % 100 !== 11 ? 0 : n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 10 || n % 100 >= 20) ? 1 : 2];

ED.clone = (x) => JSON.parse(JSON.stringify(x));
