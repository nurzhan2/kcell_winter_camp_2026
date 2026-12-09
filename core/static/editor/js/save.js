// Сохранение и разбор ошибок валидации 400
(function () {
  function flat(data) {
    if (!data) return [];
    if (Array.isArray(data)) return data.flatMap(flat);
    if (typeof data === 'string') return [data];
    if (data.errors) return flat(data.errors);
    if (data.detail) return [String(data.detail)];
    return Object.entries(data).flatMap(([k, v]) => flat(v).map((m) => `${k}: ${m}`));
  }

  // привязываем сообщение к элементу: "elements[2]" или упоминание id
  function parse(msgs) {
    const els = ED.tpl.elements;
    return msgs.map((msg) => {
      let el = null;
      const m = /elements\[(\d+)\]/.exec(msg);
      if (m && els[+m[1]]) el = els[+m[1]].id;
      else {
        const words = msg.split(/[^A-Za-z0-9_-]+/);
        const hit = els.find((e) => words.includes(e.id));
        if (hit) el = hit.id;
      }
      return {el, msg};
    });
  }

  ED.save = async function ({quiet} = {}) {
    const t = ED.tpl;
    if (!t) return false;
    ED.authFail = false;
    if (!ED.USE_MOCK && !window.ED_AUTH) {
      ED.authFail = true; // печать может продолжить с сохранённой версией
      ED.status(ED.LOGIN_MSG, 'err');
      return false;
    }
    try {
      const saved = ED.isNew
        ? await ED.api('POST', '/api/templates/', t)
        : await ED.api('PUT', `/api/templates/${t.slug}/`, t);
      t.version = saved.version || t.version;
      ED.isNew = false;
      ED.dirty = false;
      ED.errors = [];
      ED.emit('errors');
      if (!quiet) ED.status(`Сохранено, версия ${t.version}`, 'ok');
      ED.refreshList();
      return true;
    } catch (e) {
      if (e.status === 400 || e.status === 409 || e.status === 422) {
        ED.errors = parse(flat(e.data));
        ED.emit('errors');
        const first = ED.errors.find((m) => m.el);
        if (first && !ED.sel) { ED.sel = first.el; ED.emit('select'); }
        ED.status(`Ошибок: ${ED.errors.length}. Они показаны рядом с элементами`, 'err');
      } else if (e.status === 401 || e.status === 403) {
        ED.authFail = true; // печать может продолжить с сохранённой версией
        ED.status(ED.LOGIN_MSG, 'err');  // сессия истекла
      } else {
        ED.status('Не удалось сохранить: ' + (e.status || e.message), 'err');
      }
      return false;
    }
  };

  document.getElementById('btn-save').onclick = () => ED.save();
  document.addEventListener('keydown', (ev) => {
    if ((ev.ctrlKey || ev.metaKey) && ev.key === 's') { ev.preventDefault(); ED.save(); }
  });
  window.addEventListener('beforeunload', (ev) => { if (ED.dirty) ev.preventDefault(); });
})();
