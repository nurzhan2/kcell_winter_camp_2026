// "История версий": список, diff с текущей, восстановление
(function () {
  const $ = (id) => document.getElementById(id);
  const modal = $('hist-modal'), list = $('ver-list'), diffBox = $('diff'), restore = $('hist-restore');
  let versions = [], picked = null, seq = 0;

  const rows = (d) => (Array.isArray(d) ? d : d.results || []);
  const num = (v) => (v.version != null ? v.version : v.n);
  const url = (slug, tail) => `/api/templates/${encodeURIComponent(slug)}/versions/${tail || ''}`;

  function when(iso) {
    const d = new Date(iso);
    return isNaN(d) ? '' : d.toLocaleString('ru-RU', {day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit'});
  }

  function drawList() {
    list.innerHTML = '';
    const cur = Math.max(...versions.map(num));
    versions.forEach((v) => {
      const n = num(v), li = document.createElement('li');
      li.className = n === picked ? 'on' : '';
      li.innerHTML = '<b><span></span><span class="cur"></span></b><small></small>';
      li.querySelector('b span').textContent = 'v' + n;
      li.querySelector('.cur').textContent = n === cur ? 'текущая' : '';
      li.querySelector('small').textContent = when(v.created_at || v.created) + (v.elements != null ? ` · ${v.elements} эл.` : '');
      li.onclick = () => pick(n, cur);
      list.appendChild(li);
    });
  }

  const text = (v) => (v == null ? '—' : typeof v === 'object' ? JSON.stringify(v) : String(v));
  const pair = (c) => (Array.isArray(c) ? c : c && typeof c === 'object' && ('from' in c || 'to' in c) ? [c.from, c.to] : [undefined, c]);

  function section(title) {
    const h = document.createElement('h4');
    h.textContent = title;
    diffBox.appendChild(h);
  }

  function chips(items, cls) {
    const w = document.createElement('div');
    items.forEach((e) => {
      const c = document.createElement('span');
      c.className = 'chip ' + cls;
      c.textContent = typeof e === 'string' ? e : `${e.id || '?'}${e.type ? ' · ' + e.type : ''}`;
      w.appendChild(c);
    });
    diffBox.appendChild(w);
  }

  function changeLine(k, c) {
    const [a, b] = pair(c);
    const d = document.createElement('div');
    d.className = 'ln';
    const key = document.createElement('span'), s = document.createElement('s'), u = document.createElement('u');
    key.textContent = k + ': ';
    s.textContent = text(a);
    u.textContent = text(b);
    d.append(key, s, ' → ', u);
    return d;
  }

  function drawDiff(d, n, cur) {
    diffBox.innerHTML = '';
    if (n === cur) { diffBox.textContent = 'Это текущая версия, отличий нет.'; return; }
    const note = document.createElement('p');
    note.className = 'muted';
    note.textContent = `Сравнение v${n} → текущая v${cur}. При восстановлении шаблон вернётся к v${n}.`;
    diffBox.appendChild(note);
    const tpl = Object.entries(d.props || d.template || {});
    if (tpl.length) { section('Шаблон'); tpl.forEach(([k, c]) => diffBox.appendChild(changeLine(k, c))); }
    if ((d.added || []).length) { section(`Добавлено после v${n} (при восстановлении пропадёт)`); chips(d.added, 'add'); }
    if ((d.removed || []).length) { section(`Удалено после v${n} (при восстановлении вернётся)`); chips(d.removed, 'del'); }
    if ((d.changed || []).length) {
      section('Изменены элементы');
      d.changed.forEach((c) => {
        const w = document.createElement('div');
        w.className = 'chg';
        const b = document.createElement('b');
        b.textContent = c.id;
        w.appendChild(b);
        Object.entries(c.fields || c.changes || {}).forEach(([k, v]) => w.appendChild(changeLine(k, v)));
        diffBox.appendChild(w);
      });
    }
    if (!diffBox.querySelector('h4')) diffBox.appendChild(Object.assign(document.createElement('p'), {textContent: 'Отличий нет.'}));
  }

  async function pick(n, cur) {
    picked = n;
    restore.disabled = n === cur;
    drawList();
    const k = ++seq;
    diffBox.textContent = 'Считаю отличия…';
    try {
      // diff версии n к текущей: показывает, чем текущий черновик отличается от неё
      const d = await ED.soft('hist', 'GET', url(ED.tpl.slug, `${n}/diff/?to=${cur}`), undefined, {realOnly: true});
      if (k === seq) drawDiff(d, n, cur);
    } catch (e) {
      if (k === seq) diffBox.textContent = 'Не удалось получить diff';
    }
  }

  async function open() {
    if (!ED.tpl) return ED.status('Сначала откройте шаблон', 'err');
    if (ED.isNew) return ED.status('Шаблон ещё не сохранён, истории нет', 'err');
    modal.hidden = false;
    list.innerHTML = '';
    diffBox.textContent = 'Загружаю…';
    restore.disabled = true;
    try {
      versions = rows(await ED.soft('hist', 'GET', url(ED.tpl.slug), undefined, {realOnly: true})).sort((a, b) => num(b) - num(a));
      $('hist-mock').hidden = !ED.mocked.hist;
      if (!versions.length) { diffBox.textContent = 'Версий пока нет.'; return; }
      const cur = num(versions[0]);
      picked = null;
      drawList();
      diffBox.textContent = 'Выберите версию слева, чтобы увидеть отличия от текущей.';
      if (versions.length > 1) pick(num(versions[1]), cur);
    } catch (e) {
      diffBox.textContent = e.unavailable ? 'История версий недоступна: сервис версий ещё не подключён к API (включите ?debug=1, чтобы посмотреть на моке).' : 'Не удалось загрузить историю версий';
    }
  }

  restore.onclick = async () => {
    if (picked == null) return;
    if (ED.dirty && !confirm('Есть несохранённые изменения, они будут потеряны. Восстановить версию v' + picked + '?')) return;
    restore.disabled = true;
    try {
      const slug = ED.tpl.slug;
      await ED.soft('hist', 'POST', url(slug, `${picked}/restore/`), undefined, {realOnly: true});
      const t = await ED.api('GET', `/api/templates/${encodeURIComponent(slug)}/`);
      modal.hidden = true;
      ED.refreshList();
      ED.setTemplate(t, false);
      ED.status(`Восстановлена v${picked}, сохранено как v${t.version}`, 'ok');
    } catch (e) {
      const m = e.data && (e.data.detail || (e.data.errors || []).join('; '));
      if (e.status === 403 || e.status === 401) {
        diffBox.innerHTML = '';
        const a = document.createElement('a');
        a.href = '/login/?next=/editor/';
        a.textContent = 'Войти';
        diffBox.append('Восстановление доступно только после входа. ', a);
      } else diffBox.textContent = 'Не удалось восстановить: ' + (m || e.status || e.message);
      restore.disabled = false;
    }
  };

  const close = () => { modal.hidden = true; seq++; };
  $('btn-history').onclick = open;
  $('hist-close').onclick = close;
  $('hist-cancel').onclick = close;
  modal.addEventListener('pointerdown', (ev) => { if (ev.target === modal) close(); });
  document.addEventListener('keydown', (ev) => { if (ev.key === 'Escape' && !modal.hidden) close(); });
})();
