// Панель слоёв: порядок в elements = z-index (последний сверху)
(function () {
  const ul = document.getElementById('layers');

  function move(i, dir) {
    const els = ED.tpl.elements, j = i + dir;
    if (j < 0 || j >= els.length) return;
    [els[i], els[j]] = [els[j], els[i]];
    ED.dirty = true;
    ED.emit('change');
    ED.emit('rebuild');
  }

  function btn(label, title, fn, off) {
    const b = document.createElement('button');
    b.className = 'mini';
    b.textContent = label;
    b.title = title;
    b.disabled = off;
    b.onclick = (ev) => { ev.stopPropagation(); fn(); };
    return b;
  }

  function draw() {
    ul.innerHTML = '';
    if (!ED.tpl) {
      ul.innerHTML = '<li class="empty-hint">Откройте шаблон, чтобы увидеть его слои.</li>';
      return;
    }
    const els = ED.tpl.elements;
    if (!els.length) {
      const li = document.createElement('li');
      li.className = 'empty-hint';
      li.textContent = 'Слоёв пока нет. Добавьте текст, фигуру или QR кнопками над холстом.';
      ul.appendChild(li);
      return;
    }
    // сверху списка слой, лежащий выше всех
    for (let i = els.length - 1; i >= 0; i--) {
      const e = els[i];
      const li = document.createElement('li');
      li.className = e.id === ED.sel ? 'on' : '';
      const t = document.createElement('span');
      t.className = 'type';
      t.textContent = e.type;
      const name = document.createElement('span');
      name.className = 'name';
      name.textContent = e.id;
      li.append(t, name,
        btn('▲', 'Выше', () => move(i, 1), i === els.length - 1),
        btn('▼', 'Ниже', () => move(i, -1), i === 0));
      li.onclick = () => { ED.sel = e.id; ED.emit('select'); };
      ul.appendChild(li);
    }
  }

  ED.on('template', draw);
  ED.on('select', draw);
  ED.on('rebuild', draw);
  draw();
})();
