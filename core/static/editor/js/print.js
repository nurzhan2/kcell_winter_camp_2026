// Печать: копии -> POST /api/print/ -> PDF в новой вкладке
(function () {
  const copies = document.getElementById('copies');
  const btn = document.getElementById('btn-print');

  btn.onclick = async () => {
    if (!ED.tpl || !ED.product) return ED.status('Выберите шаблон и товар', 'err');
    const n = Math.max(1, parseInt(copies.value, 10) || 1);
    // вкладку открываем сразу, пока есть жест пользователя, иначе её заблокирует браузер
    const win = window.open('', '_blank');
    btn.disabled = true;
    try {
      // печать идёт по сохранённому шаблону; причину отказа (ошибки или нет входа) ED.save уже показал
      if ((ED.dirty || ED.isNew) && !(await ED.save({quiet: true}))) throw {shown: true};
      ED.status('Генерирую PDF…');
      const blob = await ED.api('POST', '/api/print/', {
        template: ED.tpl.slug,
        items: [{product: ED.product.id, copies: n}],
        page: 'A4', margin_mm: 8, gap_mm: 2, cut_marks: true,
      }, {blob: true});
      const url = URL.createObjectURL(blob);
      if (win) win.location = url; else window.open(url, '_blank');
      ED.status(`PDF готов: ${n} шт.`, 'ok');
    } catch (e) {
      if (win) win.close();
      if (e.shown) return;
      const msg = e.data && (e.data.errors || e.data.detail);
      ED.status('Печать не удалась: ' + (Array.isArray(msg) ? msg.join('; ') : msg || e.status || e.message), 'err');
    } finally {
      btn.disabled = false;
    }
  };
})();
