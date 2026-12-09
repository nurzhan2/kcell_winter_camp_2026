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

  function buildBar() {
    bar.innerHTML = '';
    const add = (label, fn, cls) => {
      const b = document.createElement('button');
      b.className = 'btn ' + (cls || '');
      b.textContent = label;
      b.onclick = fn;
      bar.appendChild(b);
      return b;
    };
    ['text', 'rect', 'circle', 'qr', 'image'].forEach((t) => add('+ ' + t, () => addEl(t)));
    add('Удалить', delSel, 'danger');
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

  function place(node, e) {
    const s = node.style;
    s.left = e.x * scale + 'px';
    s.top = e.y * scale + 'px';
    s.width = e.w * scale + 'px';
    s.height = e.h * scale + 'px';
  }

  function paint(node, e) {
    node.className = `el el-${e.type}` + (e.id === ED.sel ? ' sel' : '') + (hasError(e) ? ' bad' : '');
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

  function hasError(e) {
    return ED.errors.some((m) => m.el === e.id);
  }

  function bindInteract(node, e) {
    interact(node)
      .draggable({
        listeners: {
          start() { node._raw = {x: e.x, y: e.y}; },
          move(ev) {
            const r = node._raw;
            r.x += ev.dx / scale;
            r.y += ev.dy / scale;
            e.x = r2(Math.min(Math.max(snap(r.x), 0), ED.tpl.width_mm - e.w));
            e.y = r2(Math.min(Math.max(snap(r.y), 0), ED.tpl.height_mm - e.h));
            place(node, e);
            touch();
          },
        },
      })
      .resizable({
        edges: {left: true, right: true, top: true, bottom: true},
        margin: 5,
        listeners: {
          start() { node._raw = {x: e.x, y: e.y, w: e.w, h: e.h}; },
          move(ev) {
            const r = node._raw;
            r.x += ev.deltaRect.left / scale;
            r.y += ev.deltaRect.top / scale;
            r.w += (ev.deltaRect.width) / scale;
            r.h += (ev.deltaRect.height) / scale;
            e.x = r2(snap(r.x));
            e.y = r2(snap(r.y));
            e.w = r2(Math.max(snap(r.w), SNAP));
            e.h = r2(Math.max(snap(r.h), SNAP));
            place(node, e);
            paint(node, e);
            touch();
          },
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

  document.addEventListener('keydown', (ev) => {
    if (!ED.tpl || !ED.sel || /INPUT|SELECT|TEXTAREA/.test(ev.target.tagName)) return;
    if (ev.key === 'Delete' || ev.key === 'Backspace') { ev.preventDefault(); delSel(); }
    const d = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1]}[ev.key];
    if (d) { ev.preventDefault(); const e = sel(); e.x = r2(e.x + d[0]); e.y = r2(e.y + d[1]); touch(); refresh(); }
  });

  ED.on('template', draw);
  ED.on('select', refresh);
  ED.on('errors', refresh);
  ED.on('product', refresh);
  ED.on('props', refresh); // правка из панели свойств
  ED.on('rebuild', draw); // смена id/размера ценника
  buildBar();
})();
