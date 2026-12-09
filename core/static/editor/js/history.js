// Undo/redo: снимки шаблона, подряд идущие правки склеиваются (пауза 350 мс)
(function () {
  const LIMIT = 100;
  let undo = [], redo = [], last = null, timer = null;

  // version не входит в снимок: она растёт при сохранении и не должна попадать в историю
  const snap = () => JSON.stringify({...ED.tpl, version: 0});

  function reset() {
    clearTimeout(timer);
    undo = [];
    redo = [];
    last = ED.tpl ? snap() : null;
  }

  function commit() {
    clearTimeout(timer);
    if (!ED.tpl) return;
    const s = snap();
    if (s === last) return;
    undo.push(last);
    if (undo.length > LIMIT) undo.shift();
    redo = [];
    last = s;
  }

  function restore(s) {
    const v = ED.tpl.version;
    ED.tpl = JSON.parse(s);
    ED.tpl.version = v;
    last = s;
    ED.dirty = true;
    if (!ED.tpl.elements.some((e) => e.id === ED.sel)) ED.sel = null;
    ED.emit('rebuild');
    ED.emit('select');
    ED.emit('change'); // обновит превью
  }

  ED.undo = function () {
    commit();
    if (!undo.length) return;
    redo.push(last);
    restore(undo.pop());
  };

  ED.redo = function () {
    commit();
    if (!redo.length) return;
    undo.push(last);
    restore(redo.pop());
  };

  ED.on('template', reset);
  ED.on('change', () => { clearTimeout(timer); timer = setTimeout(commit, 350); });

  document.addEventListener('keydown', (ev) => {
    if (!ED.tpl || !(ev.ctrlKey || ev.metaKey) || /INPUT|SELECT|TEXTAREA/.test(ev.target.tagName)) return;
    const k = ev.key.toLowerCase();
    if (k === 'z' && !ev.shiftKey) { ev.preventDefault(); ED.undo(); }
    else if (k === 'y' || (k === 'z' && ev.shiftKey)) { ev.preventDefault(); ED.redo(); }
  });
})();
