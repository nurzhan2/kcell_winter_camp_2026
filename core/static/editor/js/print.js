// Окно печати: товары с копиями, формат листа, превью всего листа и PDF
(function () {
  const $ = (id) => document.getElementById(id);
  const modal = $('print-modal'), list = $('pm-items'), frame = $('pm-frame');
  const page = $('pm-page'), margin = $('pm-margin'), gap = $('pm-gap'), cut = $('pm-cut');
  const count = $('pm-count'), err = $('pm-err'), busy = $('pm-busy'), pdfBtn = $('pm-pdf');
  const SIZES = {A4: [210, 297], A5: [148, 210]};
  let copies = {};   // id товара -> число копий (0 = не печатать)
  let timer = null, seq = 0;

  const num = (el, d) => { const v = parseFloat(el.value); return Number.isFinite(v) && v >= 0 ? v : d; };

  function items() {
    return Object.entries(copies).filter(([, n]) => n > 0).map(([product, n]) => ({product, copies: n}));
  }

  function body() {
    return {template: ED.tpl.slug, items: items(), page: page.value, margin_mm: num(margin, 8), gap_mm: num(gap, 2), cut_marks: cut.checked};
  }

  // та же формула, что в services/layout.py
  function perSheet() {
    const [pw, ph] = SIZES[page.value], m = num(margin, 8), g = num(gap, 2);
    const cols = Math.floor((pw - 2 * m + g) / (ED.tpl.width_mm + g));
    const rows = Math.floor((ph - 2 * m + g) / (ED.tpl.height_mm + g));
    return cols > 0 && rows > 0 ? cols * rows : 0;
  }

  function summary() {
    const total = items().reduce((s, i) => s + i.copies, 0), per = perSheet();
    if (!per) { count.textContent = 'Ценник не помещается на лист'; return false; }
    const pages = Math.ceil(total / per);
    count.innerHTML = '';
    const a = document.createElement('b'), c = document.createElement('b');
    a.textContent = per;
    c.textContent = pages;
    count.append(a, ' ценников на лист · ', c, ' ' + plural(pages, ['лист', 'листа', 'листов']) + ` (всего ${total} шт.)`);
    return total > 0;
  }

  const plural = (n, f) => f[n % 10 === 1 && n % 100 !== 11 ? 0 : n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 10 || n % 100 >= 20) ? 1 : 2];

  function showErr(msg) { err.hidden = !msg; err.textContent = msg || ''; }

  function later() {
    clearTimeout(timer);
    const ok = summary();
    pdfBtn.disabled = !ok;
    if (!ok) { showErr(perSheet() ? 'Выберите хотя бы один товар' : 'Уменьшите поля/зазор или выберите другой размер листа'); frame.removeAttribute('srcdoc'); return; }
    showErr('');
    timer = setTimeout(preview, 350);
  }

  async function preview() {
    const n = ++seq;
    busy.hidden = false;
    try {
      const html = await ED.api('POST', '/api/print/preview/', body(), {text: true});
      if (n === seq) frame.srcdoc = html;
    } catch (e) {
      if (n === seq) showErr(msgOf(e));
    } finally {
      if (n === seq) busy.hidden = true;
    }
  }

  function msgOf(e) {
    const m = e.data && (e.data.errors || e.data.detail);
    return Array.isArray(m) ? m.join('; ') : m || (typeof e.data === 'object' && e.data ? JSON.stringify(e.data) : '') || e.status || e.message;
  }

  function drawItems() {
    list.innerHTML = '';
    ED.products.forEach((p) => {
      const li = document.createElement('li');
      const on = document.createElement('input');
      on.type = 'checkbox';
      on.checked = copies[p.id] > 0;
      const name = document.createElement('span');
      name.className = 'name';
      name.textContent = p.name;
      const n = document.createElement('input');
      n.type = 'number';
      n.min = 1;
      n.max = 200;
      n.value = copies[p.id] || 1;
      n.disabled = !on.checked;
      on.onchange = () => { n.disabled = !on.checked; copies[p.id] = on.checked ? Math.max(1, parseInt(n.value, 10) || 1) : 0; later(); };
      n.oninput = () => { if (on.checked) { copies[p.id] = Math.min(200, Math.max(1, parseInt(n.value, 10) || 1)); later(); } };
      li.append(on, name, n);
      list.appendChild(li);
    });
  }

  async function open() {
    if (!ED.tpl) return ED.status('Сначала откройте шаблон', 'err');
    if (ED.USE_MOCK) return ED.status('Печать недоступна в мок-режиме', 'err');
    // сервер печатает сохранённую версию шаблона
    let stale = false;
    if (ED.dirty || ED.isNew) {
      if (!(await ED.save({quiet: true}))) {
        // без входа сохранить нельзя, но напечатать сохранённую на сервере версию можно
        if (!(ED.authFail && !ED.isNew)) return;
        stale = true;
      }
    }
    $('pm-warn').hidden = !stale;
    copies = {};
    if (ED.product) copies[ED.product.id] = 4;
    drawItems();
    modal.hidden = false;
    later();
  }

  function close() { modal.hidden = true; seq++; clearTimeout(timer); }

  pdfBtn.onclick = async () => {
    pdfBtn.disabled = true;
    showErr('');
    try {
      const b = body();
      const blob = await ED.api('POST', '/api/print/', b, {blob: true});
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${b.template}.pdf`;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 10000);
      ED.status('PDF готов', 'ok');
    } catch (e) {
      showErr('Печать не удалась: ' + msgOf(e));
    } finally {
      pdfBtn.disabled = false;
    }
  };

  [page, margin, gap, cut].forEach((el) => el.addEventListener('input', later));
  $('btn-print').onclick = open;
  $('pm-close').onclick = close;
  $('pm-cancel').onclick = close;
  modal.addEventListener('pointerdown', (ev) => { if (ev.target === modal) close(); });
  document.addEventListener('keydown', (ev) => {
    if (ev.key === 'Escape' && !modal.hidden) close();
    else if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === 'p') { ev.preventDefault(); if (modal.hidden) open(); }
  });
})();
