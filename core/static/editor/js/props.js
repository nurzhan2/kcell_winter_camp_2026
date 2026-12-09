// Правая панель: свойства ценника и выбранного элемента
(function () {
  const box = document.getElementById('props');
  let unit = 'mm';

  const NUM = (k, label, step) => ({k, label, kind: 'num', step: step || 1});
  const GEO = [NUM('x', 'x, мм', 0.5), NUM('y', 'y, мм', 0.5), NUM('w', 'w, мм', 0.5), NUM('h', 'h, мм', 0.5)];
  const FIELDS = {
    text: [...GEO,
      {k: 'bind', label: 'bind (путь)', kind: 'str'}, {k: 'template', label: 'template', kind: 'str'},
      NUM('font_size', 'font_size, pt', 0.5), NUM('weight', 'weight', 100),
      {k: 'color', label: 'color', kind: 'color'},
      {k: 'align', label: 'align', kind: 'sel', opts: ['left', 'center', 'right']},
      {k: 'valign', label: 'valign', kind: 'sel', opts: ['top', 'middle', 'bottom']},
      {k: 'fit', label: 'fit', kind: 'sel', opts: ['', 'shrink']}],
    rect: [...GEO, {k: 'fill', label: 'fill', kind: 'color'}, NUM('radius_mm', 'radius, мм', 0.5)],
    circle: [...GEO, {k: 'fill', label: 'fill', kind: 'color'}],
    qr: [...GEO, {k: 'bind', label: 'bind (данные)', kind: 'str'}, {k: 'color', label: 'color', kind: 'color'}],
    image: [...GEO, {k: 'src', label: 'src', kind: 'str'}],
    line: [...GEO, {k: 'color', label: 'color', kind: 'color'}],
  };

  const cur = () => ED.tpl.elements.find((e) => e.id === ED.sel);
  const touch = (rebuild) => { ED.dirty = true; ED.emit('change'); ED.emit(rebuild ? 'rebuild' : 'props'); };

  function input(f, obj, onSet) {
    const wrap = document.createElement('label');
    wrap.className = 'field';
    const cap = document.createElement('span');
    cap.textContent = f.label;
    let inp;
    if (f.kind === 'sel') {
      inp = document.createElement('select');
      f.opts.forEach((o) => inp.add(new Option(o || '—', o)));
    } else {
      inp = document.createElement('input');
      inp.type = f.kind === 'num' ? 'number' : f.kind === 'color' ? 'color' : 'text';
      if (f.kind === 'num') inp.step = f.step;
    }
    inp.dataset.k = f.k;
    let v = obj[f.k];
    if (f.kind === 'color' && !/^#[0-9a-f]{6}$/i.test(v || '')) v = expand(v);
    inp.value = v == null ? '' : v;
    inp.oninput = () => {
      let val = inp.value;
      if (f.kind === 'num') val = val === '' ? undefined : parseFloat(val);
      else if (val === '' && f.kind !== 'color') val = undefined;
      onSet(f.k, val);
    };
    wrap.append(cap, inp);
    return wrap;
  }

  // "#fff" -> "#ffffff": input[type=color] принимает только полный вид
  function expand(c) {
    if (/^#[0-9a-f]{3}$/i.test(c || '')) return '#' + [...c.slice(1)].map((x) => x + x).join('');
    return '#000000';
  }

  function set(obj, k, val, rebuild) {
    if (val === undefined || Number.isNaN(val)) delete obj[k]; else obj[k] = val;
    touch(rebuild);
  }

  function section(title) {
    const h = document.createElement('h3');
    h.textContent = title;
    box.appendChild(h);
  }

  function errorsFor(id) {
    return ED.errors.filter((m) => m.el === id);
  }

  function drawErrors(list, title) {
    if (!list.length) return;
    const d = document.createElement('div');
    d.className = 'errs';
    if (title) { const b = document.createElement('b'); b.textContent = title; d.appendChild(b); }
    list.forEach((m) => { const p = document.createElement('div'); p.textContent = m.msg; d.appendChild(p); });
    box.appendChild(d);
  }

  function sizeFields(t) {
    const k = unit === 'cm' ? 0.1 : 1;
    const row = document.createElement('div');
    row.className = 'two';
    [['width_mm', 'Ширина'], ['height_mm', 'Высота']].forEach(([key, label]) => {
      const w = document.createElement('label');
      w.className = 'field';
      const cap = document.createElement('span');
      cap.textContent = `${label}, ${unit === 'cm' ? 'см' : 'мм'}`;
      const inp = document.createElement('input');
      inp.type = 'number';
      inp.step = unit === 'cm' ? 0.1 : 1;
      inp.min = 1;
      inp.value = Math.round(t[key] * k * 100) / 100;
      inp.oninput = () => { const v = parseFloat(inp.value); if (v > 0) set(t, key, Math.round(v / k * 100) / 100, true); };
      w.append(cap, inp);
      row.appendChild(w);
    });
    box.appendChild(row);
    const u = document.createElement('div');
    u.className = 'seg';
    [['mm', 'мм'], ['cm', 'см']].forEach(([val, label]) => {
      const b = document.createElement('button');
      b.className = 'btn' + (unit === val ? ' primary' : '');
      b.textContent = label;
      b.onclick = () => { unit = val; draw(); };
      u.appendChild(b);
    });
    box.appendChild(u);
  }

  const KEYS = [['T R O Q I', 'добавить элемент'], ['← ↑ ↓ →', 'сдвиг 0,5 мм (Shift: 5)'], ['Alt', 'без привязки'],
    ['Ctrl+D', 'дублировать'], ['Ctrl+Z / Y', 'отмена / повтор'], ['Del', 'удалить'], ['Ctrl+S', 'сохранить']];

  function hint() {
    const d = document.createElement('div');
    d.className = 'hint';
    d.innerHTML = '<span class="ms">ads_click</span><b>Выберите элемент на холсте</b><p class="muted">Или добавьте новый кнопками над холстом.</p><dl></dl>';
    const dl = d.querySelector('dl');
    KEYS.forEach(([k, t]) => {
      const dt = document.createElement('dt'), dd = document.createElement('dd');
      dt.innerHTML = '<kbd></kbd>';
      dt.firstChild.textContent = k;
      dd.textContent = t;
      dl.append(dt, dd);
    });
    return d;
  }

  function draw() {
    box.innerHTML = '';
    const t = ED.tpl;
    if (!t) return;
    section('Ценник');
    drawErrors(errorsFor(null), 'Ошибки шаблона');
    box.appendChild(input({k: 'name', label: 'Название', kind: 'str'}, t, (k, v) => set(t, k, v)));
    // slug меняется только у ещё не сохранённого шаблона
    if (ED.isNew) box.appendChild(input({k: 'slug', label: 'slug', kind: 'str'}, t, (k, v) => set(t, k, v)));
    sizeFields(t);
    box.appendChild(input({k: 'background', label: 'Фон', kind: 'color'}, t, (k, v) => set(t, k, v, true)));

    const e = ED.sel && cur();
    if (!e) {
      box.appendChild(hint());
      return;
    }
    section(`Элемент: ${e.type}`);
    drawErrors(errorsFor(e.id));
    box.appendChild(input({k: 'id', label: 'id', kind: 'str'}, e, (k, v) => {
      if (!v || t.elements.some((o) => o !== e && o.id === v)) return; // пустой или дубль
      ED.sel = v;
      set(e, k, v, true);
    }));
    (FIELDS[e.type] || GEO).forEach((f) => box.appendChild(input(f, e, (k, v) => set(e, k, v))));
  }

  // поля панели не перерисовываем при правке из панели (терялся бы фокус)
  ED.on('template', draw);
  ED.on('select', draw);
  ED.on('errors', draw);
  ED.on('rebuild', draw);
  // перемещение/ресайз мышью меняют геометрию: обновим поля без пересоздания
  ED.on('change', () => {
    const e = ED.sel && cur();
    if (!e || box.contains(document.activeElement)) return;
    ['x', 'y', 'w', 'h'].forEach((k) => { const i = box.querySelector(`[data-k="${k}"]`); if (i) i.value = e[k]; });
  });
  draw();
})();
