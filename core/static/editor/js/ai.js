// "Сгенерировать ИИ": описание и/или фото -> POST /api/templates/generate/ -> черновик в редакторе
(function () {
  const $ = (id) => document.getElementById(id);
  const btn = $('btn-ai'), modal = $('ai-modal'), prompt = $('ai-prompt'), img = $('ai-img');
  const log = $('ai-log'), err = $('ai-err'), go = $('ai-go');
  let busy = false;

  function showErr(m) { err.hidden = !m; err.textContent = m || ''; }

  // генерация тратит платные токены, поэтому только после входа (как сохранение)
  const LOGIN = 'Генерация ИИ доступна после входа: кнопка «Войти» вверху справа';
  const guest = () => !ED.USE_MOCK && !window.ED_AUTH;

  function step(text, cls) {
    const li = document.createElement('li');
    li.textContent = text;
    if (cls) li.className = cls;
    log.appendChild(li);
    return li;
  }

  const open = () => {
    modal.hidden = false;
    $('ai-mock').hidden = !ED.mocked.ai;
    showErr(guest() ? LOGIN : '');
    prompt.focus();
  };
  const close = () => { if (!busy) modal.hidden = true; };

  async function generate() {
    const text = prompt.value.trim(), file = img.files[0];
    if (guest()) return showErr(LOGIN);
    if (!text && !file) return showErr('Опишите ценник или загрузите фото');
    if (ED.dirty && !confirm('Есть несохранённые изменения. Результат откроется как новый черновик. Продолжить?')) return;
    showErr('');
    busy = true;
    go.disabled = true;
    log.hidden = false;
    log.innerHTML = '';
    const wait = step('Отправляю запрос модели', 'run');
    try {
      let body = {prompt: text};
      if (file) { body = new FormData(); body.append('prompt', text); body.append('image', file); }
      const r = await ED.soft('ai', 'POST', '/api/templates/generate/', body);
      wait.remove();
      // лог приходит целиком вместе с ответом, показываем по строке, чтобы был виден ход самопроверки
      for (const line of r.log || []) {
        step(line, /^Самопроверка/.test(line) ? 'chk' : '');
        await new Promise((ok) => setTimeout(ok, 350));
      }
      const lint = r.lint ? `, оценка ${r.lint.grade} ${r.lint.score}/100` : '';
      step(`Итераций: ${r.iterations || 1}${lint}`, 'ok');
      await new Promise((ok) => setTimeout(ok, 700));
      busy = false;
      modal.hidden = true;
      await ED.refreshList();
      const t = r.template;
      t.slug = await freeSlug(t.slug || 'ai-template');
      ED.setTemplate(t, true);
      ED.status('Черновик от ИИ открыт, проверьте и сохраните', 'ok');
    } catch (e) {
      wait.remove();
      const m = e.data && (e.data.detail || (e.data.errors || []).join('; '));
      if (e.status === 401 || e.status === 403) showErr(LOGIN);  // сессия истекла
      else if (e.status === 429) showErr('Лимит генераций ИИ исчерпан: ' + (m || 'попробуйте позже'));
      else showErr(e.status === 503 ? (m || 'ИИ не настроен: нет ключа PRICETAGS_AI_KEY') : 'Не удалось сгенерировать: ' + (m || e.status || e.message));
    } finally {
      busy = false;
      go.disabled = false;
    }
  }

  // слаг черновика не должен совпасть с существующим шаблоном
  async function freeSlug(slug) {
    const d = await ED.api('GET', '/api/templates/');
    const have = new Set((Array.isArray(d) ? d : d.results || []).map((t) => t.slug));
    let s = slug, n = 2;
    while (have.has(s)) s = `${slug}-${n++}`;
    return s;
  }

  $('ai-pick').onclick = () => img.click();
  img.onchange = () => { $('ai-file').textContent = img.files[0] ? img.files[0].name : 'файл не выбран'; };
  go.onclick = generate;
  btn.onclick = open;
  $('ai-close').onclick = close;
  $('ai-cancel').onclick = close;
  modal.addEventListener('pointerdown', (ev) => { if (ev.target === modal) close(); });
  document.addEventListener('keydown', (ev) => { if (ev.key === 'Escape' && !modal.hidden) close(); });

  // кнопка видна только если ИИ включён
  ED.soft('ai', 'GET', ['/api/ai/status/', '/api/ai/status']).then((s) => { btn.hidden = !(s && s.enabled); }).catch(() => {});
})();
