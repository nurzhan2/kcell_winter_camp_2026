// Живое превью: выбор товара + iframe с /api/templates/{slug}/preview/
(function () {
  const sel = document.getElementById('product');
  const frame = document.getElementById('preview');
  const note = document.getElementById('preview-note');
  let timer = null;

  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));

  // упрощённый рендер для мок-режима; на проде HTML приходит с сервера
  function mockHtml(t, p) {
    const els = t.elements.map((e) => {
      const g = `left:${e.x}mm;top:${e.y}mm;width:${e.w}mm;height:${e.h}mm;`;
      if (e.type === 'text') {
        const al = {middle: 'center', bottom: 'flex-end'}[e.valign] || 'flex-start';
        return `<div style="${g}position:absolute;display:flex;flex-direction:column;justify-content:${al};font-size:${e.font_size || 8}pt;font-weight:${e.weight || 400};color:${e.color || '#111'};text-align:${e.align || 'left'};line-height:1.1;overflow:hidden">${esc(ED.textOf(e, p))}</div>`;
      }
      if (e.type === 'rect' || e.type === 'circle') {
        const r = e.type === 'circle' ? '50%' : (e.radius_mm || 0) + 'mm';
        return `<div style="${g}position:absolute;background:${e.fill || 'none'};border-radius:${r}"></div>`;
      }
      return `<div style="${g}position:absolute;background:repeating-linear-gradient(45deg,#eee,#eee 2px,#ddd 2px,#ddd 4px);font:8px sans-serif">${e.type}</div>`;
    }).join('');
    const b = t.border || {};
    return `<!doctype html><meta charset="utf-8"><body style="margin:8px;background:#e5e5ea"><div style="position:relative;width:${t.width_mm}mm;height:${t.height_mm}mm;background:${t.background || '#fff'};outline:1px ${b.style || 'solid'} ${b.color || '#bbb'};font-family:Inter,sans-serif">${els}</div></body>`;
  }

  async function update() {
    const t = ED.tpl, p = ED.product;
    if (!t || !p) return;
    if (ED.USE_MOCK) { frame.srcdoc = mockHtml(t, p); note.textContent = 'мок-превью'; return; }
    if (ED.isNew) { note.textContent = 'сохраните шаблон, чтобы увидеть серверное превью'; return; }
    if (ED.dirty && ED.save) {
      note.textContent = 'сохраняю…';
      if (!(await ED.save({quiet: true}))) { note.textContent = 'есть ошибки, превью устарело'; return; }
    }
    frame.removeAttribute('srcdoc');
    frame.src = `/api/templates/${encodeURIComponent(t.slug)}/preview/?product=${encodeURIComponent(p.id)}&_=${Date.now()}`;
    note.textContent = 'серверное превью';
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
    ED.products = rows(d);
    ED.products.forEach((p) => sel.add(new Option(p.name, p.id)));
    ED.product = ED.products[0];
    ED.emit('product');
    update();
  }).catch(() => { note.textContent = 'товары не загрузились'; });
})();
