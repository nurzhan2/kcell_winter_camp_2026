// Панель "Качество": оценка шаблона, список проблем, исправления (lint / autofix)
(function () {
  const box = document.getElementById('quality');
  let timer = null, seq = 0, busy = false;
  const ICON = {error: 'error', warning: 'warning', info: 'info'};

  const touch = () => { ED.dirty = true; ED.emit('change'); ED.emit('rebuild'); };
  const body = () => ({template: ED.tpl, product: ED.product ? ED.product.id : undefined});

  function head() {
    const h = document.createElement('div');
    h.className = 'q-head';
    const t = document.createElement('h3');
    t.textContent = 'Качество';
    h.appendChild(t);
    if (ED.mocked.lint) {
      const m = document.createElement('span');
      m.className = 'mock-tag';
      m.textContent = 'мок';
      m.title = 'Проверка качества ещё не в API, показан мок по контракту';
      h.appendChild(m);
    }
    if (ED.lint) {
      const g = document.createElement('span');
      g.className = 'grade g' + ED.lint.grade;
      g.innerHTML = '<b></b><small></small>';
      g.firstChild.textContent = ED.lint.grade;
      g.lastChild.textContent = `${ED.lint.score}/100`;
      h.appendChild(g);
    }
    return h;
  }

  function applyFix(issue) {
    const f = issue.fix, el = f && ED.tpl.elements.find((e) => e.id === f.element_id);
    if (!el) return;
    Object.entries(f).forEach(([k, v]) => { if (k !== 'op' && k !== 'element_id') el[k] = v; });
    ED.sel = el.id;
    touch();
    ED.emit('select');
  }

  async function fixAll() {
    busy = true;
    draw();
    try {
      const r = await ED.soft('lint', 'POST', '/api/templates/autofix/', {template: ED.tpl, issues: ED.lint ? ED.lint.issues : undefined});
      ED.tpl.elements = r.template.elements;
      ['width_mm', 'height_mm', 'background'].forEach((k) => { if (r.template[k] != null) ED.tpl[k] = r.template[k]; });
      if (!ED.tpl.elements.some((e) => e.id === ED.sel)) ED.sel = null;
      touch();
      ED.emit('select');
      ED.status('Исправлено автоматически', 'ok');
    } catch (e) {
      ED.status('Не удалось исправить автоматически', 'err');
    } finally {
      busy = false;
      draw();
    }
  }

  function item(i) {
    const li = document.createElement('li');
    li.className = `q-item ${i.level}` + (i.element_id && i.element_id === ED.sel ? ' on' : '');
    const ic = document.createElement('span');
    ic.className = 'ms';
    ic.textContent = ICON[i.level] || 'info';
    const txt = document.createElement('div');
    const msg = document.createElement('div');
    msg.className = 'q-msg';
    msg.textContent = i.message;
    txt.appendChild(msg);
    if (i.element_id) {
      const el = document.createElement('div');
      el.className = 'q-el';
      el.textContent = i.element_id;
      txt.appendChild(el);
    }
    li.append(ic, txt);
    if (i.fix) {
      const act = document.createElement('div');
      act.className = 'q-act';
      const b = document.createElement('button');
      b.className = 'q-fix';
      b.textContent = 'Исправить';
      b.onclick = (ev) => { ev.stopPropagation(); applyFix(i); };
      act.appendChild(b);
      li.appendChild(act);
    }
    li.onclick = () => {
      if (!i.element_id || !ED.tpl.elements.some((e) => e.id === i.element_id)) return;
      ED.sel = i.element_id;
      ED.emit('select');
    };
    return li;
  }

  function draw() {
    box.innerHTML = '';
    box.hidden = !ED.tpl;
    if (!ED.tpl) return;
    box.appendChild(head());
    if (!ED.lint) {
      const p = document.createElement('p');
      p.className = 'muted';
      p.textContent = ED.lintErr || 'Проверяю…';
      box.appendChild(p);
      return;
    }
    const issues = ED.lint.issues;
    if (!issues.length) {
      const p = document.createElement('p');
      p.className = 'q-ok';
      p.textContent = 'Проблем не найдено';
      box.appendChild(p);
      return;
    }
    const ul = document.createElement('ul');
    ul.className = 'q-list';
    issues.forEach((i) => ul.appendChild(item(i)));
    box.appendChild(ul);
    if (issues.filter((i) => i.fix).length > 1) {
      const b = document.createElement('button');
      b.className = 'btn primary tool q-all';
      b.disabled = busy;
      b.innerHTML = '<span class="ms">auto_fix_high</span><span class="tl">Исправить всё</span>';
      b.onclick = fixAll;
      box.appendChild(b);
    }
  }

  async function run() {
    if (!ED.tpl) return;
    const n = ++seq;
    try {
      const r = await ED.soft('lint', 'POST', '/api/templates/lint/', body());
      if (n !== seq) return;
      ED.lint = r;
      ED.lintErr = '';
    } catch (e) {
      if (n !== seq) return;
      ED.lint = null;
      ED.lintErr = 'Проверка не удалась';
    }
    draw();
    ED.emit('lint');
  }

  function later() { clearTimeout(timer); timer = setTimeout(run, 400); }

  ED.on('template', () => { ED.lint = null; draw(); run(); });
  ED.on('change', later);
  ED.on('product', later);
  ED.on('select', draw);
  draw();
})();
