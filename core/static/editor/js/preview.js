// Живое превью: выбор товара + iframe с /api/templates/{slug}/preview/
(function () {
  const sel = document.getElementById('product');
  const frame = document.getElementById('preview');
  const note = document.getElementById('preview-note');
  let timer = null;
  frame.setAttribute('sandbox', ''); // превью только для показа, скрипты и same-origin не нужны

  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));

  // значения из шаблона (может быть импортирован) приводим к безопасным типам
  const num = (v, d = 0) => (Number.isFinite(Number(v)) ? Number(v) : d);
  const color = (v, d) => (/^#[0-9a-f]{3,8}$/i.test(v || '') ? v : d);
  const pick = (v, list, d) => (list.includes(v) ? v : d);

  // упрощённый рендер для мок-режима; на проде HTML приходит с сервера
  function mockHtml(t, p) {
    const els = t.elements.map((e) => {
      const g = `left:${num(e.x)}mm;top:${num(e.y)}mm;width:${num(e.w)}mm;height:${num(e.h)}mm;`;
      if (e.type === 'text') {
        const al = {middle: 'center', bottom: 'flex-end'}[e.valign] || 'flex-start';
        return `<div style="${g}position:absolute;display:flex;flex-direction:column;justify-content:${al};font-size:${num(e.font_size, 8)}pt;font-weight:${num(e.weight, 400)};color:${color(e.color, '#111')};text-align:${pick(e.align, ['left', 'center', 'right'], 'left')};line-height:1.1;overflow:hidden">${esc(ED.textOf(e, p))}</div>`;
      }
      if (e.type === 'rect' || e.type === 'circle') {
        const r = e.type === 'circle' ? '50%' : num(e.radius_mm) + 'mm';
        return `<div style="${g}position:absolute;background:${color(e.fill, 'none')};border-radius:${r}"></div>`;
      }
      return `<div style="${g}position:absolute;background:repeating-linear-gradient(45deg,#eee,#eee 2px,#ddd 2px,#ddd 4px);font:8px sans-serif">${esc(e.type)}</div>`;
    }).join('');
    const b = t.border || {};
    const bs = pick(b.style, ['solid', 'dashed', 'dotted'], 'solid');
    return `<!doctype html><meta charset="utf-8"><body style="margin:8px;background:#e5e5ea"><div style="position:relative;width:${num(t.width_mm)}mm;height:${num(t.height_mm)}mm;background:${color(t.background, '#fff')};outline:1px ${bs} ${color(b.color, '#bbb')};font-family:Inter,sans-serif">${els}</div></body>`;
  }

  let seq = 0;
  let hasPost = null; // null: не проверяли, false: на сервере нет POST /api/templates/preview/

  // превью черновика без сохранения; при 404/405 откат на PUT + GET
  async function serverPreview(t, p, n) {
    if (hasPost !== false) {
      try {
        const html = await ED.api('POST', '/api/templates/preview/', {template: t, product: p.id}, {text: true});
        if (n !== seq) return;
        hasPost = true;
        frame.srcdoc = html;
        note.textContent = 'серверное превью (черновик)';
        return;
      } catch (e) {
        if (e.status !== 404 && e.status !== 405) {
          if (n === seq) note.textContent = 'ошибка в шаблоне, превью не обновлено';
          return;
        }
        hasPost = false;
      }
    }
    if (ED.isNew) { note.textContent = 'сохраните шаблон, чтобы увидеть серверное превью'; return; }
    if (ED.dirty && ED.save) {
      note.textContent = 'сохраняю…';
      if (!(await ED.save({quiet: true}))) { note.textContent = 'есть ошибки, превью устарело'; return; }
    }
    if (n !== seq) return;
    frame.removeAttribute('srcdoc');
    frame.src = `/api/templates/${encodeURIComponent(t.slug)}/preview/?product=${encodeURIComponent(p.id)}&_=${Date.now()}`;
    note.textContent = 'серверное превью (после сохранения)';
  }

  async function update() {
    const t = ED.tpl, p = ED.product;
    if (!t || !p) return;
    const n = ++seq;
    if (ED.USE_MOCK) { frame.srcdoc = mockHtml(t, p); note.textContent = 'мок-превью'; return; }
    await serverPreview(t, p, n);
  }

  function later() {
    clearTimeout(timer);
    timer = setTimeout(update, 400);
  }

  sel.onchange = () => {
    ED.product = ED.products.find((x) => x.id === sel.value);
    ED.emit('product');
    update();
  };

  ED.on('change', later);
  ED.on('template', update);

  const rows = (d) => (Array.isArray(d) ? d : d.results || []);
  ED.api('GET', '/api/products/').then((d) => {
    // реальный API кладёт поля товара в data, мок отдаёт их плоско
    ED.products = rows(d).map((p) => ({...(p.data || {}), ...p}));
    ED.products.forEach((p) => sel.add(new Option(p.name, p.id)));
    ED.product = ED.products.find((p) => p.id === ED.DEFAULT_PRODUCT) || ED.products[0];
    sel.value = ED.product ? ED.product.id : '';
    ED.emit('product');
    update();
  }).catch(() => { note.textContent = 'товары не загрузились'; });
})();
