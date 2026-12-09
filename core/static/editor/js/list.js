// Левая колонка: список шаблонов, новый, импорт JSON
(function () {
  const ul = document.getElementById('tpl-list');
  let items = [];

  const rows = (d) => (Array.isArray(d) ? d : d.results || []);

  async function load() {
    items = rows(await ED.api('GET', '/api/templates/'));
    draw();
  }

  // при открытии сразу показываем шаблон по умолчанию, чтобы холст и превью не были пустыми
  async function openDefault() {
    const want = new URLSearchParams(location.search).get('template') || 'full-installment';
    const t = items.find((x) => x.slug === want) || items[0];
    if (t && !ED.tpl) ED.setTemplate(await ED.api('GET', `/api/templates/${t.slug}/`), false);
  }

  function draw() {
    ul.innerHTML = '';
    items.forEach((t) => {
      const li = document.createElement('li');
      li.className = 'card' + (ED.tpl && ED.tpl.slug === t.slug && !ED.isNew ? ' on' : '');
      li.innerHTML = '<div class="thumb"><span class="ms">sell</span></div><b></b><small></small>';
      li.querySelector('b').textContent = t.name;
      li.querySelector('small').textContent = `${t.width_mm}×${t.height_mm} мм`;
      li.title = t.slug;
      li.onclick = () => open(t.slug);
      ul.appendChild(li);
      if (!ED.USE_MOCK) ED.fillThumb(li.querySelector('.thumb'), t);
    });
  }

  async function open(slug) {
    if (ED.dirty && !confirm('Есть несохранённые изменения. Открыть другой шаблон?')) return;
    ED.setTemplate(await ED.api('GET', `/api/templates/${slug}/`), false);
  }

  // единая точка смены черновика: перерисовывают все панели
  ED.setTemplate = function (t, isNew) {
    ED.tpl = ED.clone(t);
    ED.isNew = !!isNew;
    ED.dirty = !!isNew;
    ED.sel = null;
    ED.errors = [];
    draw();
    ED.emit('template');
  };

  ED.refreshList = load;

  document.getElementById('btn-new').onclick = () => {
    if (ED.dirty && !confirm('Есть несохранённые изменения. Создать новый?')) return;
    ED.setTemplate({slug: 'new-template', name: 'Новый шаблон', version: 1, width_mm: 85, height_mm: 60,
      background: '#ffffff', border: {color: '#b5b5b5', style: 'dashed', radius_mm: 3}, elements: []}, true);
  };

  const file = document.getElementById('file-import');
  document.getElementById('btn-import').onclick = () => file.click();
  file.onchange = async () => {
    const f = file.files[0];
    file.value = '';
    if (!f) return;
    try {
      let t;
      if (ED.USE_MOCK) t = await ED.api('POST', '/api/templates/import/', JSON.parse(await f.text()));
      else { const fd = new FormData(); fd.append('file', f); t = await ED.api('POST', '/api/templates/import/', fd); }
      await load();
      ED.setTemplate(t, false);
      ED.status('Импортирован: ' + t.slug, 'ok');
    } catch (e) {
      ED.status('Импорт не удался: ' + ((e.data && e.data.errors) || [e.message || e.status]).join('; '), 'err');
    }
  };

  const mock = document.getElementById('mock-toggle');
  mock.checked = ED.USE_MOCK;
  document.getElementById('mock-wrap').hidden = !ED.DEBUG;
  mock.onchange = () => { localStorage.setItem('ed_mock', mock.checked ? '1' : '0'); location.reload(); };

  load().then(openDefault).catch(() => ED.status('Не удалось загрузить шаблоны (включите мок?)', 'err'));
})();
