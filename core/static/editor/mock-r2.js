// Мок эндпоинтов раунда 2 по agents/ROUND2.md: lint/autofix (A), ai (B), версии (C).
// Оборачивает MOCK.request: остальные маршруты уходят в mock.js.
(function () {
  const clone = (x) => JSON.parse(JSON.stringify(x));
  const wait = (v, ms = 120) => new Promise((r) => setTimeout(() => r(v), ms));
  const fail = (status, data) => Promise.reject({status, data});
  const base = MOCK.request.bind(MOCK);
  const KK = /[ӘәҒғҚқҢңӨөҰұҮүҺһІ]/;

  // ---------- lint ----------
  const hex = (c) => {
    let s = String(c || '').replace('#', '');
    if (s.length === 3) s = [...s].map((x) => x + x).join('');
    return /^[0-9a-f]{6}/i.test(s) ? [0, 2, 4].map((i) => parseInt(s.slice(i, i + 2), 16)) : null;
  };
  const lum = (rgb) => {
    const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(rgb[0]) + 0.7152 * f(rgb[1]) + 0.0722 * f(rgb[2]);
  };
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const inside = (a, b) => a.x >= b.x - 0.01 && a.y >= b.y - 0.01 && a.x + a.w <= b.x + b.w + 0.01 && a.y + a.h <= b.y + b.h + 0.01;
  const cross = (a, b) => Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x) > 0.3 && Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y) > 0.3;
  const isPrice = (e) => /price/i.test(e.id) || /price_/.test(e.template || e.bind || '');
  const r1 = (v) => Math.round(v * 10) / 10;

  function lint(t) {
    const issues = [];
    const add = (level, code, el, message, fix) => issues.push({level, code, element_id: el ? el.id : null, message, ...(fix ? {fix: {op: 'set', element_id: el.id, ...fix}} : {})});
    const els = t.elements || [];
    const texts = els.filter((e) => e.type === 'text');
    els.forEach((e) => {
      if (e.type === 'qr') {
        if (e.w < 15) add('error', 'qr_too_small', e, `QR ${r1(e.w)} мм: со 30 см не сканируется, нужно от 15 мм`, {w: 15, h: 15});
      }
      if (e.type === 'text') {
        const fs = e.font_size || 8;
        if (isPrice(e) && fs < 10) add('warning', 'price_font_small', e, `Цена набрана ${fs} pt: покупатель не прочтёт с расстояния, нужно от 10 pt`, {font_size: 10});
        else if (fs < 6) add('warning', 'text_font_small', e, `Шрифт ${fs} pt слишком мелкий для печати, нужно от 6 pt`, {font_size: 6});
        // фон под текстом: самый верхний прямоугольник, внутри которого лежит текст
        const under = els.filter((o) => (o.type === 'rect' || o.type === 'circle') && o !== e && o.fill && inside(e, o)).pop();
        const bg = hex(under ? under.fill : t.background) || [255, 255, 255], fg = hex(e.color || '#111111');
        if (fg) {
          const need = fs >= 14 || ((e.weight || 400) >= 700 && fs >= 11) ? 3 : 4.5, got = ratio(fg, bg);
          if (got < need) add('error', 'low_contrast', e, `Контраст ${got.toFixed(1)}:1, для такого текста нужно от ${need}:1`, {color: lum(bg) > 0.4 ? '#111111' : '#ffffff'});
        }
      }
      const out = e.x < -0.01 || e.y < -0.01 || e.x + e.w > t.width_mm + 0.01 || e.y + e.h > t.height_mm + 0.01;
      if (out) {
        const w = Math.min(e.w, t.width_mm), h = Math.min(e.h, t.height_mm);
        add('error', 'out_of_bounds', e, 'Элемент выходит за границы ценника', {x: r1(Math.min(Math.max(e.x, 0), t.width_mm - w)), y: r1(Math.min(Math.max(e.y, 0), t.height_mm - h)), w, h});
      } else if ((e.type === 'text' || e.type === 'qr') && Math.min(e.x, e.y, t.width_mm - e.x - e.w, t.height_mm - e.y - e.h) < 1.5) {
        const f = {};
        if (e.x < 1.5) f.x = 1.5;
        if (e.y < 1.5) f.y = 1.5;
        if (t.width_mm - e.x - e.w < 1.5) f.x = r1(t.width_mm - e.w - 1.5);
        if (t.height_mm - e.y - e.h < 1.5) f.y = r1(t.height_mm - e.h - 1.5);
        add('info', 'cut_margin', e, 'Меньше 1,5 мм до края: при резке элемент может задеть линию реза', f.x >= 0 && f.y >= 0 || (f.x == null && f.y == null) ? f : null);
      }
    });
    const hit = [...texts, ...els.filter((e) => e.type === 'qr')];
    for (let i = 0; i < hit.length; i++) for (let j = i + 1; j < hit.length; j++) {
      if (cross(hit[i], hit[j])) add('warning', 'overlap', hit[j], `Пересекается с «${hit[i].id}»`);
    }
    if (texts.length && !texts.some((e) => KK.test(e.template || ''))) {
      add('warning', 'no_kazakh_text', null, 'Нет текста на казахском. Закон о языках РК: информация для потребителя должна быть и на государственном языке');
    }
    const pen = {error: 12, warning: 6, info: 2};
    const score = Math.max(0, 100 - issues.reduce((s, i) => s + pen[i.level], 0));
    return {score, grade: score >= 90 ? 'A' : score >= 75 ? 'B' : score >= 60 ? 'C' : 'D', issues};
  }

  function applyFixes(t, issues) {
    const out = clone(t);
    (issues || []).forEach((i) => {
      if (!i.fix || i.fix.op !== 'set') return;
      const el = out.elements.find((e) => e.id === i.fix.element_id);
      if (el) Object.entries(i.fix).forEach(([k, v]) => { if (k !== 'op' && k !== 'element_id') el[k] = v; });
    });
    return out;
  }

  // ---------- версии ----------
  const versions = {}; // slug -> [{version, created_at, snapshot}]
  const ago = (min) => new Date(Date.now() - min * 60000).toISOString();

  async function seedVersions(slug) {
    if (versions[slug]) return;
    const cur = await base('GET', `/api/templates/${slug}/`);
    const v1 = clone(cur);
    versions[slug] = [{version: cur.version, created_at: ago(180), snapshot: v1}];
    if (slug === 'full-installment') {
      // чуть истории для показа: v1 исходная, v2 с мелким QR, v3 без точки, v4 текущая
      const a = clone(cur), b = clone(cur);
      a.version = 2;
      const q = a.elements.find((e) => e.type === 'qr');
      if (q) { q.w = 12; q.h = 12; }
      b.version = 3;
      b.elements = b.elements.filter((e) => e.id !== 'dot');
      cur.version = 4;
      for (let i = 0; i < 3; i++) await base('PUT', `/api/templates/${slug}/`, cur); // поднимаем версию в сторе
      versions[slug].push({version: 2, created_at: ago(95), snapshot: a}, {version: 3, created_at: ago(40), snapshot: b},
        {version: 4, created_at: ago(5), snapshot: clone(cur)});
    }
  }

  function diff(a, b) {
    const ids = (t) => Object.fromEntries((t.elements || []).map((e) => [e.id, e]));
    const A = ids(a), B = ids(b);
    const added = Object.keys(B).filter((k) => !A[k]).map((k) => B[k]);
    const removed = Object.keys(A).filter((k) => !B[k]).map((k) => A[k]);
    const changed = [];
    Object.keys(A).filter((k) => B[k]).forEach((k) => {
      const f = {};
      new Set([...Object.keys(A[k]), ...Object.keys(B[k])]).forEach((p) => {
        if (JSON.stringify(A[k][p]) !== JSON.stringify(B[k][p])) f[p] = {from: A[k][p], to: B[k][p]};
      });
      if (Object.keys(f).length) changed.push({id: k, fields: f});
    });
    const template = {};
    ['name', 'width_mm', 'height_mm', 'background'].forEach((p) => {
      if (a[p] !== b[p]) template[p] = {from: a[p], to: b[p]};
    });
    return {from: a.version, to: b.version, added, removed, changed, template};
  }

  // ---------- ИИ ----------
  function generated(prompt) {
    const ts = Date.now().toString(36);
    return {slug: 'ai-' + ts, name: 'ИИ: ' + (prompt || 'по фото').slice(0, 40), version: 1, width_mm: 70, height_mm: 50, background: '#ffffff',
      border: {color: '#b5b5b5', style: 'dashed', radius_mm: 2},
      elements: [
        {id: 'title', type: 'text', x: 3, y: 3, w: 64, h: 8, bind: 'name', font_size: 8, weight: 600, align: 'left', color: '#111111', fit: 'shrink'},
        {id: 'plate', type: 'rect', x: 3, y: 13, w: 40, h: 10, fill: '#8b2fc9', radius_mm: 1.5},
        {id: 'installment', type: 'text', x: 3, y: 13, w: 40, h: 10, template: '{installment.monthly_payment|money} x {installment.months}', font_size: 14, weight: 700, color: '#ffffff', align: 'center', valign: 'middle'},
        {id: 'price', type: 'text', x: 3, y: 36, w: 36, h: 8, template: '{price_with_tariff|money} {currency|symbol}', font_size: 12, weight: 700, color: '#111111'},
        {id: 'hint', type: 'text', x: 3, y: 26, w: 40, h: 6, template: 'Бөліп төлеу / Рассрочка', font_size: 6.5, weight: 400, color: '#444444'},
        {id: 'qr', type: 'qr', x: 47, y: 25, w: 18, h: 18, bind: 'qr_data', color: '#000000'},
      ]};
  }

  window.MOCK.request = async function (method, url, body) {
    const u = new URL(url, location.origin);
    const p = u.pathname.replace(/\/+$/, '').split('/').filter(Boolean);
    if (p[1] === 'ai' && p[2] === 'status') return wait({enabled: true, model: 'мок'});
    if (p[1] === 'templates' && method === 'POST' && p[2] === 'lint') return wait(lint(body.template), 150);
    if (p[1] === 'templates' && method === 'POST' && p[2] === 'autofix') {
      const t = applyFixes(body.template, lint(body.template).issues);
      return wait({template: t, lint: lint(t)}, 150);
    }
    if (p[1] === 'templates' && method === 'POST' && p[2] === 'generate') {
      const prompt = body instanceof FormData ? body.get('prompt') : body.prompt;
      const t = generated(prompt);
      t.elements[0].font_size = 8;
      t.elements.find((e) => e.id === 'qr').w = 12; // первая попытка «модели» с ошибками
      const first = lint(t);
      const fixed = applyFixes(t, first.issues);
      const second = lint(fixed);
      return wait({template: fixed, lint: second, iterations: 2, log: [
        'Итерация 1: модель вернула шаблон 70×50 мм, 6 элементов',
        `Самопроверка: ${first.grade} ${first.score}/100, проблем: ${first.issues.length}` + (first.issues.length ? ' (' + first.issues.map((i) => i.code).join(', ') + ')' : ''),
        'Итерация 2: ошибки отправлены модели на исправление',
        `Самопроверка: ${second.grade} ${second.score}/100, проблем: ${second.issues.length}`,
        'Готово: шаблон открыт как черновик',
      ]}, 1800);
    }
    if (p[1] === 'templates' && p[3] === 'versions') {
      const slug = p[2];
      await seedVersions(slug);
      const list = versions[slug];
      if (!p[4]) return wait(clone(list).map((v) => ({version: v.version, created_at: v.created_at, name: v.snapshot.name, elements: v.snapshot.elements.length})).reverse());
      const n = +p[4], v = list.find((x) => x.version === n);
      if (!v) return fail(404, {detail: 'Версия не найдена'});
      if (p[5] === 'diff') {
        const to = +u.searchParams.get('to'), w = list.find((x) => x.version === to);
        if (!w) return fail(404, {detail: 'Версия не найдена'});
        return wait(diff(v.snapshot, w.snapshot));
      }
      if (p[5] === 'restore' && method === 'POST') {
        const t = clone(v.snapshot);
        t.slug = slug;
        const saved = await base('PUT', `/api/templates/${slug}/`, t);
        list.push({version: saved.version, created_at: new Date().toISOString(), snapshot: clone(saved)});
        return wait(saved);
      }
    }
    if (p[1] === 'templates' && p[2] && !p[3] && (method === 'PUT' || method === 'PATCH')) await seedVersions(p[2]); // снимок до первой правки
    const res = await base(method, url, body);
    // сохранение шаблона = новая версия в истории
    if (p[1] === 'templates' && p[2] && !p[3] && (method === 'PUT' || method === 'PATCH') && res) {
      if (!versions[p[2]].some((v) => v.version === res.version)) versions[p[2]].push({version: res.version, created_at: new Date().toISOString(), snapshot: clone(res)});
    }
    return res;
  };
})();
