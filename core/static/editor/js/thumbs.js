// Миниатюры шаблонов: берём серверное превью (лист с одним ценником) и вырезаем из него сам ценник
(function () {
  const PX = 96 / 25.4; // css-пикселей в мм
  const cache = new Map(); // slug@version -> Promise<srcdoc>

  // HTML-страница с одним ценником в левом верхнем углу, стили (шрифты) берём из ответа сервера
  function cut(html) {
    const doc = new DOMParser().parseFromString(html, 'text/html');
    const tag = doc.querySelector('.tag');
    if (!tag) throw new Error('нет ценника в превью');
    const css = [...doc.querySelectorAll('style')].map((s) => s.textContent).join(' ');
    return `<!doctype html><meta charset="utf-8"><style>${css} body{background:none;overflow:hidden}</style>${tag.outerHTML}`;
  }

  ED.thumb = function (t) {
    const key = `${t.slug}@${t.version}`;
    if (!cache.has(key)) {
      const url = `/api/templates/${encodeURIComponent(t.slug)}/preview/?product=${encodeURIComponent(ED.DEFAULT_PRODUCT)}`;
      const p = ED.api('GET', url, undefined, {text: true}).then(cut);
      p.catch(() => cache.delete(key));
      cache.set(key, p);
    }
    return cache.get(key);
  };

  // iframe по размеру ценника, масштабируется в коробку box через CSS-переменные
  ED.fillThumb = function (box, t) {
    const frame = document.createElement('iframe');
    frame.setAttribute('sandbox', '');
    frame.setAttribute('tabindex', '-1');
    frame.title = t.name;
    const w = t.width_mm * PX, h = t.height_mm * PX;
    const k = Math.min(box.clientWidth / w, box.clientHeight / h, 1.5) * 0.92;
    frame.style.setProperty('--w', w + 'px');
    frame.style.setProperty('--h', h + 'px');
    frame.style.setProperty('--k', k);
    ED.thumb(t).then((doc) => {
      if (!box.isConnected) return;
      frame.srcdoc = doc;
      box.replaceChildren(frame);
    }).catch(() => { box.classList.add('fail'); });
  };
})();
