(function () {
  const $ = s => document.querySelector(s);
  const view = $('#view');
  const DONE = ['done', 'finished', 'success', 'ready', 'completed'];
  const FAIL = ['failed', 'error'];
  const state = { products: [], templates: [], sel: {}, tpl: null, tab: 'scan', step: null, q: '' };
  let stopScan = null, pollTimer = null;

  const el = (tag, attrs = {}, ...kids) => {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (k === 'class') n.className = v;
      else if (k.startsWith('on')) n.addEventListener(k.slice(2), v);
      else n.setAttribute(k, v);
    }
    n.append(...kids.flat().filter(x => x != null));
    return n;
  };
  const money = n => String(n).replace(/\B(?=(\d{3})+$)/g, ' ');
  const toast = msg => {
    const t = $('#toast'); t.textContent = msg; t.hidden = false;
    clearTimeout(toast.t); toast.t = setTimeout(() => t.hidden = true, 2600);
  };

  async function api(path, opts = {}) {
    if (window.USE_MOCK) return window.mockApi(path, opts);
    // csrftoken нужен Django, если пользователь залогинен (общая сессия с редактором)
    const csrf = (document.cookie.match(/(?:^|; )csrftoken=([^;]+)/) || [])[1] || '';
    const r = await fetch(path, { ...opts, headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf, ...opts.headers } });
    if (!r.ok) throw Object.assign(new Error('HTTP ' + r.status), { status: r.status, body: await r.json().catch(() => ({})) });
    return r.json();
  }
  const list = d => Array.isArray(d) ? d : d.results || [];
  // API кладёт цены в product.data; разворачиваем в плоский товар
  const flat = p => ({ ...p, ...(p.data || {}) });
  // download_url приходит с хостом сервера; на телефоне нужен тот же origin, что у страницы
  const rel = u => { if (!u) return u; const x = new URL(u, location.href); return x.pathname + x.search; };
  async function listAll(path) {
    let d = await api(path), out = list(d);
    while (d.next) { d = await api(new URL(d.next, location.href).pathname + new URL(d.next, location.href).search); out = out.concat(list(d)); }
    return out;
  }

  // история заданий: храним id, статус обновляем опросом
  const jobsLog = () => JSON.parse(localStorage.getItem('jobs') || '[]');
  const saveJob = j => {
    const all = jobsLog().filter(x => x.id !== j.id);
    localStorage.setItem('jobs', JSON.stringify([j, ...all].slice(0, 30)));
  };

  const count = () => Object.keys(state.sel).length;
  function badge() {
    const b = $('#cart-badge'), n = count();
    b.hidden = !n; b.textContent = n + ' выбрано';
  }

  async function loadData() {
    [state.products, state.templates] = await Promise.all([listAll('/api/products/'), listAll('/api/templates/')]);
    state.products = state.products.map(flat);
    state.tpl = state.tpl || (state.templates[0] || {}).slug;
  }

  function go(tab, step = null) {
    stopScan && stopScan(); stopScan = null;
    clearTimeout(pollTimer);
    state.tab = tab; state.step = step; $('#toast').hidden = true;
    document.querySelectorAll('.nav button').forEach(b => b.classList.toggle('on', b.dataset.tab === tab));
    ({ scan: scanView, products: productsView, jobs: jobsView })[tab]();
    badge(); scrollTo(0, 0);
  }

  // ---------- сканер ----------
  function scanView() {
    $('#title').textContent = 'Сканер';
    const found = el('div');
    const cam = el('div', { class: 'cam' });
    const manual = el('input', { type: 'text', placeholder: 'или вставьте ссылку из QR', inputmode: 'url' });
    view.replaceChildren(cam, found,
      el('div', { class: 'row' }, manual, el('button', { class: 'btn sec', style: 'flex:none;width:110px', onclick: () => lookup(manual.value.trim(), true) }, 'Найти')));
    let busy = false;

    async function lookup(qr, manualInput) {
      if (!qr || (busy && !manualInput)) return;
      busy = true;
      try {
        const p = flat(await api('/api/products/lookup/?qr=' + encodeURIComponent(qr)));
        navigator.vibrate && navigator.vibrate(60);
        showFound(p);
      } catch (e) {
        toast(e.status === 404 ? 'Товар не найден по этому QR' : 'Ошибка связи с сервером');
        setTimeout(() => busy = false, 1500);
      }
    }
    function showFound(p) {
      found.replaceChildren(el('div', { class: 'card on' },
        el('div', { class: 'nm' }, p.name),
        el('div', { class: 'price' }, `${money(p.price_with_tariff)} ₸`),
        el('div', { class: 'mut' }, `${money(p.installment.monthly_payment)} ₸ × ${p.installment.months} мес`),
        el('div', { class: 'row' },
          el('button', { class: 'btn sec', onclick: () => { state.sel[p.id] = state.sel[p.id] || 1; badge(); toast('Добавлено'); found.replaceChildren(); busy = false; } }, 'В список'),
          el('button', { class: 'btn', onclick: () => { state.sel = { [p.id]: 1 }; go('products', 'tpl'); } }, 'Печатать'))));
    }
    stopScan = startCamera(cam, lookup);
  }

  function startCamera(box, onCode) {
    let stream, stopped = false, fb;
    const video = el('video', { playsinline: '', muted: '', autoplay: '' });
    box.append(video);
    async function start() {
      try {
        if (!('BarcodeDetector' in window)) throw 0;
        const det = new BarcodeDetector({ formats: ['qr_code'] });
        stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } });
        video.srcObject = stream; await video.play();
        const tick = async () => {
          if (stopped) return;
          try { const r = await det.detect(video); if (r[0]) onCode(r[0].rawValue); } catch (_) {}
          setTimeout(tick, 250);
        };
        tick();
      } catch (_) { await fallback(); }
    }
    async function fallback() {
      video.remove();
      if (!window.Html5Qrcode) await new Promise(res => {
        const s = el('script', { src: window.MOBILE.vendor }); s.onload = res; s.onerror = res; document.head.append(s);
      });
      if (!window.Html5Qrcode || stopped) return box.append(el('div', { class: 'empty' }, 'Камера недоступна. Вставьте ссылку вручную.'));
      box.append(el('div', { id: 'qr-fallback' }));
      fb = new Html5Qrcode('qr-fallback');
      fb.start({ facingMode: 'environment' }, { fps: 8, qrbox: 220 }, t => onCode(t), () => {})
        .catch(() => box.append(el('div', { class: 'empty' }, 'Нет доступа к камере.')));
    }
    start();
    return () => {
      stopped = true;
      stream && stream.getTracks().forEach(t => t.stop());
      fb && fb.isScanning && fb.stop().catch(() => {});
    };
  }

  // ---------- товары ----------
  function productsView() {
    if (state.step === 'tpl') return tplView();
    if (state.step === 'gen') return genView();
    $('#title').textContent = 'Товары';
    const listBox = el('div');
    const search = el('input', { type: 'search', placeholder: 'Поиск по названию', value: state.q, oninput: e => { state.q = e.target.value; draw(); } });
    const bar = el('div', { class: 'bar' });
    view.replaceChildren(search, listBox, bar);

    function draw() {
      const q = state.q.toLowerCase();
      const rows = state.products.filter(p => p.name.toLowerCase().includes(q));
      listBox.replaceChildren(...(rows.length ? rows.map(row) : [el('div', { class: 'empty' }, 'Ничего не найдено')]));
      bar.replaceChildren(el('button', { class: 'btn', disabled: count() ? null : '', onclick: () => go('products', 'tpl') },
        count() ? `Далее: шаблон (${count()})` : 'Выберите товары'));
      if (!count()) bar.firstChild.setAttribute('disabled', '');
      else bar.firstChild.removeAttribute('disabled');
      badge();
    }
    function row(p) {
      const on = p.id in state.sel;
      const toggle = () => { on ? delete state.sel[p.id] : state.sel[p.id] = 1; draw(); };
      const step = d => e => { e.stopPropagation(); state.sel[p.id] = Math.max(1, Math.min(200, state.sel[p.id] + d)); draw(); };
      return el('div', { class: 'card item' + (on ? ' on' : ''), onclick: toggle },
        el('div', { class: 'chk' }, on ? '✓' : ''),
        el('div', { class: 'info' }, el('div', { class: 'nm' }, p.name), el('div', { class: 'price' }, `${money(p.price_with_tariff)} ₸`)),
        on ? el('div', { class: 'step' }, el('button', { onclick: step(-1) }, '−'), el('b', {}, state.sel[p.id]), el('button', { onclick: step(1) }, '+')) : null);
    }
    draw();
  }

  // ---------- шаблон ----------
  function tplView() {
    $('#title').textContent = 'Шаблон';
    const first = state.products.find(p => p.id in state.sel) || state.products[0];
    const cards = state.templates.map(t => {
      const pv = el('div', { class: 'pv' });
      const w = (t.width_mm || 85) * 3.78, h = (t.height_mm || 67) * 3.78;
      const f = el('iframe', { width: w, height: h, title: t.name, loading: 'lazy' });
      const url = `/api/templates/${t.slug}/preview/?product=${encodeURIComponent(first.id)}`;
      // preview отдаёт лист A4 с ценником в углу: оставляем только сам ценник
      f.addEventListener('load', () => {
        const d = f.contentDocument; if (!d || !d.head) return;
        d.head.append(Object.assign(d.createElement('style'), { textContent:
          `body{background:#fff!important}.sheet{width:${t.width_mm}mm!important;height:${t.height_mm}mm!important;margin:0!important;box-shadow:none!important}.slot{left:0!important;top:0!important}.cut{display:none}` }));
      });
      if (window.USE_MOCK) window.mockApi(url).then(r => f.srcdoc = r.html); else f.src = url;
      pv.append(f);
      requestAnimationFrame(() => {
        const k = Math.min(pv.clientWidth / w, pv.clientHeight / h);
        f.style.transform = `scale(${k})`; f.style.left = (pv.clientWidth - w * k) / 2 + 'px'; f.style.top = (pv.clientHeight - h * k) / 2 + 'px';
      });
      return el('div', { class: 'card tpl' + (t.slug === state.tpl ? ' on' : ''), onclick: () => { state.tpl = t.slug; tplView(); } },
        pv, el('div', { class: 'cap' }, el('b', {}, t.name), el('span', { class: 'mut' }, `${t.width_mm}×${t.height_mm} мм`)));
    });
    const total = Object.values(state.sel).reduce((a, b) => a + b, 0);
    view.replaceChildren(...cards,
      el('div', { class: 'bar' }, el('div', { class: 'row' },
        el('button', { class: 'btn sec', style: 'flex:none;width:100px', onclick: () => go('products') }, 'Назад'),
        el('button', { class: 'btn', onclick: () => go('products', 'gen') }, `Создать PDF (${total})`))));
  }

  // ---------- генерация ----------
  async function genView() {
    $('#title').textContent = 'Генерация';
    const status = el('h2', {}, 'Отправляем…');
    const prog = el('div', { class: 'prog ind' }, el('i'));
    const out = el('div');
    view.replaceChildren(status, prog, out);
    const items = Object.entries(state.sel).map(([product, copies]) => ({ product, copies }));
    const tags = items.reduce((s, i) => s + i.copies, 0);
    try {
      const j = await api('/api/print-jobs/', { method: 'POST',
        body: JSON.stringify({ template: state.tpl, items, page: 'A4', margin_mm: 8, gap_mm: 2, cut_marks: true }) });
      saveJob({ id: j.id, template: state.tpl, tags, ts: Date.now(), status: j.status });
      poll(j.id, status, prog, out);
    } catch (e) {
      status.textContent = e.status === 413 ? 'Слишком много ценников' : 'Не удалось создать задание';
      out.append(el('button', { class: 'btn sec', onclick: () => go('products', 'tpl') }, 'Назад'));
    }
  }

  async function poll(id, status, prog, out) {
    let j;
    try { j = await api(`/api/print-jobs/${id}/`); } catch (_) { j = { status: 'running' }; }
    const log = jobsLog().find(x => x.id === id) || { id };
    saveJob({ ...log, status: j.status, url: rel(j.download_url), pages: j.pages });
    if (state.tab !== 'products' || state.step !== 'gen') return;
    if (DONE.includes(j.status)) {
      status.textContent = `Готово: ${j.tags || ''} ценников, ${j.pages || '?'} стр.`;
      prog.classList.remove('ind'); prog.firstChild.style.width = '100%';
      return out.replaceChildren(...jobButtons(rel(j.download_url)), el('button', { class: 'btn sec', onclick: () => { state.sel = {}; go('products'); } }, 'Новый набор'));
    }
    if (FAIL.includes(j.status)) {
      status.textContent = 'Ошибка генерации';
      prog.classList.remove('ind');
      return out.replaceChildren(el('button', { class: 'btn sec', onclick: () => go('products', 'tpl') }, 'Назад'));
    }
    status.textContent = j.status === 'running' ? 'Генерируем PDF…' : 'В очереди…';
    pollTimer = setTimeout(() => poll(id, status, prog, out), 1000);
  }

  function jobButtons(url) {
    const canShare = !!navigator.share;
    return [
      el('div', { class: 'row' },
        el('a', { class: 'btn', href: url, target: '_blank', style: 'text-decoration:none;display:grid;place-items:center' }, 'Открыть'),
        el('a', { class: 'btn sec', href: url, download: 'kcell-price-tags.pdf', style: 'text-decoration:none;display:grid;place-items:center' }, 'Скачать')),
      el('button', { class: 'btn', style: 'margin:10px 0', onclick: () => share(url) }, canShare ? 'Поделиться (Telegram / WhatsApp)' : 'Поделиться'),
      el('button', { class: 'btn sec', style: 'margin-bottom:10px', onclick: () => print(url) }, 'Печать')
    ];
  }

  async function share(url) {
    try {
      const blob = await (await fetch(url)).blob();
      const file = new File([blob], 'kcell-price-tags.pdf', { type: 'application/pdf' });
      if (navigator.canShare && navigator.canShare({ files: [file] })) return await navigator.share({ files: [file], title: 'Ценники Kcell' });
      if (navigator.share) return await navigator.share({ title: 'Ценники Kcell', url: new URL(url, location.href).href });
      toast('Поделиться недоступно, скачайте файл');
    } catch (e) { if (e.name !== 'AbortError') toast('Не удалось поделиться'); }
  }
  const print = url => { const w = open(url, '_blank'); w && w.addEventListener('load', () => w.print()); };

  // ---------- задания ----------
  function jobsView() {
    $('#title').textContent = 'Задания';
    const log = jobsLog();
    if (!log.length) return view.replaceChildren(el('div', { class: 'empty' }, 'Заданий пока нет'));
    view.replaceChildren(...log.map(j => {
      const st = DONE.includes(j.status) ? 'done' : FAIL.includes(j.status) ? 'failed' : '';
      const card = el('div', { class: 'card' },
        el('div', { class: 'item' }, el('div', { class: 'info' }, el('b', {}, j.template), el('div', { class: 'mut' }, `${j.tags} ценн. · ${new Date(j.ts).toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' })}`)),
          el('span', { class: 'st ' + st }, j.status)),
        st === 'done' && j.url ? el('div', { style: 'margin-top:10px' }, ...jobButtons(j.url)) : null);
      if (!st) api(`/api/print-jobs/${j.id}/`).then(r => { saveJob({ ...j, status: r.status, url: rel(r.download_url) }); if (r.status !== j.status && state.tab === 'jobs') jobsView(); }).catch(() => {});
      return card;
    }));
  }

  // ---------- офлайн-баннер ----------
  const netState = () => {
    $('#offline').hidden = navigator.onLine;
    document.body.classList.toggle('off', !navigator.onLine);
  };
  addEventListener('online', () => { netState(); toast('Сеть появилась'); });
  addEventListener('offline', netState);
  netState();

  // ---------- старт ----------
  document.querySelectorAll('.nav button').forEach(b => b.onclick = () => go(b.dataset.tab));
  loadData().catch(() => toast('Не удалось загрузить данные')).finally(() => go('scan'));
  if ('serviceWorker' in navigator) navigator.serviceWorker.register(window.MOBILE.sw, { scope: '/m/' }).catch(() => {});
})();
