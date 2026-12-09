// Центр: холст в реальном масштабе, сетка 1 мм, привязка, drag/resize (interact.js), добавление/удаление
(function () {
  const stage = document.getElementById('stage');
  const bar = document.getElementById('toolbar');
  const SNAP = 1;
  let scale = 6; // px на мм
  let tag = null;

  const snap = (v) => Math.round(v / SNAP) * SNAP;
  const r2 = (v) => Math.round(v * 100) / 100;
  const sel = () => ED.tpl.elements.find((e) => e.id === ED.sel);

  function touch() { ED.dirty = true; ED.emit('change'); }

  const ADD = [
    ['text', 'title', 'Текст', 'T'],
    ['rect', 'crop_square', 'Прямоугольник', 'R'],
    ['circle', 'circle', 'Круг', 'O'],
    ['qr', 'qr_code_2', 'QR', 'Q'],
    ['image', 'image', 'Картинка', 'I'],
  ];

  function tool(label, icon, tip, fn, cls) {
    const b = document.createElement('button');
    b.className = 'btn tool ' + (cls || '');
    b.dataset.tip = tip;
    b.setAttribute('aria-label', tip);
    b.innerHTML = '<span class="ms"></span>' + (label ? '<span class="tl"></span>' : '');
    b.firstChild.textContent = icon;
    if (label) b.lastChild.textContent = label;
    b.onclick = fn;
    bar.appendChild(b);
    return b;
  }

  function sep() {
    const s = document.createElement('span');
    s.className = 'sep';
    bar.appendChild(s);
  }

  function buildBar() {
    bar.innerHTML = '';
    ADD.forEach(([t, icon, label, key]) => tool(label, icon, `${label} (${key})`, () => addEl(t)));
    sep();
    tool('', 'undo', 'Отменить (Ctrl+Z)', () => ED.undo());
    tool('', 'redo', 'Повторить (Ctrl+Y)', () => ED.redo());
    tool('', 'content_copy', 'Дублировать (Ctrl+D)', dup);
    tool('', 'delete', 'Удалить (Del)', delSel, 'danger');
    const sp = document.createElement('span');
    sp.className = 'grow';
    bar.appendChild(sp);
    const z = document.createElement('label');
    z.className = 'zoom';
    z.innerHTML = 'Зум <input type="range" min="2" max="14" step="0.5"><span></span>';
    const rg = z.querySelector('input'), out = z.querySelector('span');
    rg.value = scale;
    out.textContent = `1 мм = ${scale} px`;
    rg.oninput = () => { scale = +rg.value; out.textContent = `1 мм = ${scale} px`; draw(); };
    bar.appendChild(z);
  }

  function newId(type) {
    let n = 1;
    while (ED.tpl.elements.some((e) => e.id === type + n)) n++;
    return type + n;
  }

  function addEl(type) {
    const t = ED.tpl;
    const base = {id: newId(type), type, x: 2, y: 2, w: Math.min(20, t.width_mm - 4), h: 8};
    const extra = {
      text: {template: '{name}', font_size: 8, weight: 400, align: 'left', color: '#111111'},
      rect: {fill: '#8b5cf6', radius_mm: 0},
      circle: {fill: '#f26f21', w: 6, h: 6},
      qr: {bind: 'qr_data', color: '#000000', w: 15, h: 15},
      image: {src: 'kcell-text.svg', w: 10, h: 5},
    }[type];
    t.elements.push({...base, ...extra});
    ED.sel = base.id;
    touch();
    draw();
    ED.emit('select');
  }

  function delSel() {
    if (!ED.sel) return;
    ED.tpl.elements = ED.tpl.elements.filter((e) => e.id !== ED.sel);
    ED.sel = null;
    touch();
    draw();
    ED.emit('select');
  }

  function dup() {
    const e = sel();
    if (!e) return;
    let id = e.id + '-copy', n = 2;
    while (ED.tpl.elements.some((o) => o.id === id)) id = `${e.id}-copy${n++}`;
    const c = {...ED.clone(e), id};
    c.x = r2(Math.min(e.x + 2, Math.max(ED.tpl.width_mm - e.w, 0)));
    c.y = r2(Math.min(e.y + 2, Math.max(ED.tpl.height_mm - e.h, 0)));
    ED.tpl.elements.push(c);
    ED.sel = id;
    touch();
    draw();
    ED.emit('select');
  }

  function place(node, e) {
    const s = node.style;
    s.left = e.x * scale + 'px';
    s.top = e.y * scale + 'px';
    s.width = e.w * scale + 'px';
    s.height = e.h * scale + 'px';
  }

  function paint(node, e) {
    node.className = `el el-${e.type}` + (e.id === ED.sel ? ' sel' : '') + (hasError(e) ? ' bad' : '') + (hasWarn(e) ? ' warn' : '');
    const s = node.style;
    s.borderRadius = e.type === 'circle' ? '50%' : (e.radius_mm || 0) * scale + 'px';
    s.background = e.type === 'rect' || e.type === 'circle' ? e.fill || 'transparent' : '';
    const lbl = node.querySelector('.lbl');
    lbl.textContent = '';
    lbl.className = 'lbl';
    lbl.style.cssText = '';
    if (e.type === 'text') {
      lbl.textContent = ED.product ? ED.textOf(e, ED.product) : e.template || e.bind || '';
      lbl.classList.add('txt');
      const ls = lbl.style;
      ls.fontSize = (e.font_size || 8) * 0.3528 * scale + 'px'; // pt -> мм -> px
      ls.fontWeight = e.weight || 400;
      ls.color = e.color || '#111';
      ls.textAlign = e.align || 'left';
      ls.justifyContent = {middle: 'center', bottom: 'flex-end'}[e.valign] || 'flex-start';
    } else if (e.type === 'qr' || e.type === 'image') {
      lbl.textContent = e.type === 'qr' ? 'QR' : 'img: ' + (e.src || '');
      lbl.classList.add('ph');
    }
  }

  function hasWarn(e) {
    return !!ED.lint && ED.lint.issues.some((i) => i.element_id === e.id && i.level !== 'info');
  }

  function hasError(e) {
    return ED.errors.some((m) => m.el === e.id);
  }

  const THR = 4; // порог прилипания к направляющим, px

  // линии, к которым можно прилипнуть: края и центр ценника и других элементов
  function targets(e) {
    const W = ED.tpl.width_mm, H = ED.tpl.height_mm;
    const xs = [0, W / 2, W], ys = [0, H / 2, H];
    ED.tpl.elements.forEach((o) => {
      if (o === e) return;
      xs.push(o.x, o.x + o.w / 2, o.x + o.w);
      ys.push(o.y, o.y + o.h / 2, o.y + o.h);
    });
    return {xs, ys};
  }

  function nearest(points, list) {
    let best = null;
    points.forEach((p) => list.forEach((t) => {
      const d = t - p;
      if (Math.abs(d) <= THR / scale && (!best || Math.abs(d) < Math.abs(best.d))) best = {d, at: t};
    }));
    return best;
  }

  function showGuides(list) {
    tag.querySelectorAll('.guide').forEach((g) => g.remove());
    list.forEach(({axis, at}) => {
      const g = document.createElement('div');
      g.className = 'guide ' + axis;
      g.style[axis === 'v' ? 'left' : 'top'] = at * scale + 'px';
      tag.appendChild(g);
    });
  }

  const hideGuides = () => showGuides([]);

  // одна координата: прилипание к направляющей, иначе к сетке; Alt отключает направляющие
  function fit(v, list, axis, guides, alt) {
    const g = alt ? null : nearest([v], list);
    if (g) { guides.push({axis, at: g.at}); return v + g.d; }
    return snap(v);
  }

  function bindInteract(node, e) {
    interact(node)
      .draggable({
        listeners: {
          start() { node._raw = {x: e.x, y: e.y}; node._t = targets(e); },
          move(ev) {
            const r = node._raw, t = node._t, guides = [];
            r.x += ev.dx / scale;
            r.y += ev.dy / scale;
            let x = snap(r.x), y = snap(r.y);
            if (!ev.altKey) {
              const gx = nearest([r.x, r.x + e.w / 2, r.x + e.w], t.xs);
              const gy = nearest([r.y, r.y + e.h / 2, r.y + e.h], t.ys);
              if (gx) { x = r.x + gx.d; guides.push({axis: 'v', at: gx.at}); }
              if (gy) { y = r.y + gy.d; guides.push({axis: 'h', at: gy.at}); }
            }
            e.x = r2(Math.min(Math.max(x, 0), ED.tpl.width_mm - e.w));
            e.y = r2(Math.min(Math.max(y, 0), ED.tpl.height_mm - e.h));
            place(node, e);
            showGuides(guides);
            touch();
          },
          end: hideGuides,
        },
      })
      .resizable({
        edges: {left: true, right: true, top: true, bottom: true},
        margin: 5,
        listeners: {
          start() { node._raw = {x: e.x, y: e.y, w: e.w, h: e.h}; node._t = targets(e); },
          move(ev) {
            const r = node._raw, t = node._t, ed = ev.edges, guides = [];
            r.x += ev.deltaRect.left / scale;
            r.y += ev.deltaRect.top / scale;
            r.w += ev.deltaRect.width / scale;
            r.h += ev.deltaRect.height / scale;
            let l = e.x, rt = e.x + e.w, tp = e.y, bt = e.y + e.h; // двигаем только тянущиеся края
            if (ed.left) l = fit(r.x, t.xs, 'v', guides, ev.altKey);
            if (ed.right) rt = fit(r.x + r.w, t.xs, 'v', guides, ev.altKey);
            if (ed.top) tp = fit(r.y, t.ys, 'h', guides, ev.altKey);
            if (ed.bottom) bt = fit(r.y + r.h, t.ys, 'h', guides, ev.altKey);
            e.w = r2(Math.max(rt - l, SNAP));
            e.h = r2(Math.max(bt - tp, SNAP));
            e.x = r2(ed.left ? rt - e.w : l);
            e.y = r2(ed.top ? bt - e.h : tp);
            place(node, e);
            paint(node, e);
            showGuides(guides);
            touch();
          },
          end: hideGuides,
        },
      });
  }

  function draw() {
    stage.innerHTML = '';
    const t = ED.tpl;
    if (!t) { stage.innerHTML = '<div class="empty">Выберите шаблон слева</div>'; return; }
    tag = document.createElement('div');
    tag.className = 'tag';
    tag.style.setProperty('--mm', scale + 'px');
    tag.style.width = t.width_mm * scale + 'px';
    tag.style.height = t.height_mm * scale + 'px';
    tag.style.background = t.background || '#fff';
    const b = t.border || {};
    tag.style.outline = b.color ? `1px ${b.style || 'solid'} ${b.color}` : '';
    t.elements.forEach((e) => {
      const n = document.createElement('div');
      n.dataset.id = e.id;
      n.innerHTML = '<span class="lbl"></span>';
      place(n, e);
      paint(n, e);
      n.addEventListener('pointerdown', () => { if (ED.sel !== e.id) { ED.sel = e.id; ED.emit('select'); } });
      tag.appendChild(n);
      bindInteract(n, e);
    });
    tag.addEventListener('pointerdown', (ev) => { if (ev.target === tag && ED.sel) { ED.sel = null; ED.emit('select'); } });
    stage.appendChild(tag);
  }

  // лёгкое обновление без пересоздания узлов (иначе ломается drag)
  function refresh() {
    if (!tag) return;
    ED.tpl.elements.forEach((e) => {
      const n = tag.querySelector(`[data-id="${CSS.escape(e.id)}"]`);
      if (n) { place(n, e); paint(n, e); }
    });
  }

  // T/R/O/Q/I добавляют элемент
  document.addEventListener('keydown', (ev) => {
    if (!ED.tpl || ev.ctrlKey || ev.metaKey || ev.altKey || /INPUT|SELECT|TEXTAREA/.test(ev.target.tagName)) return;
    const hit = ADD.find((a) => a[3].toLowerCase() === ev.key.toLowerCase());
    if (hit) { ev.preventDefault(); addEl(hit[0]); }
  });

  document.addEventListener('keydown', (ev) => {
    if (!ED.tpl || !ED.sel || /INPUT|SELECT|TEXTAREA/.test(ev.target.tagName)) return;
    const ctrl = ev.ctrlKey || ev.metaKey;
    if (ctrl && ev.key.toLowerCase() === 'd') { ev.preventDefault(); dup(); return; }
    if (ctrl) return;
    if (ev.key === 'Delete' || ev.key === 'Backspace') { ev.preventDefault(); delSel(); return; }
    const d = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1]}[ev.key];
    if (!d) return;
    ev.preventDefault();
    const step = ev.shiftKey ? 5 : 0.5, e = sel(), t = ED.tpl;
    e.x = r2(Math.min(Math.max(e.x + d[0] * step, 0), t.width_mm - e.w));
    e.y = r2(Math.min(Math.max(e.y + d[1] * step, 0), t.height_mm - e.h));
    touch();
    refresh();
  });

  ED.on('template', draw);
  ED.on('select', refresh);
  ED.on('errors', refresh);
  ED.on('lint', refresh);
  ED.on('product', refresh);
  ED.on('props', refresh); // правка из панели свойств
  ED.on('rebuild', draw); // смена id/размера ценника
  buildBar();
})();
