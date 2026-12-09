// Мок API по контракту (agents/CONTRACT.md §3). Включается через USE_MOCK.
(function () {
  const products = [
    {id: 'samsung-galaxy-s25-fe-128-white', name: 'Samsung Galaxy S25 FE 5G White, 128 GB', currency: 'KZT',
     price_without_tariff: 414990, price_with_tariff: 414996, installment: {monthly_payment: 69166, months: 6},
     tariff: {minutes_to_other_networks: 120, internet_gb: 30}, qr_data: 'https://activ.kz/shop/shorturl/yvFZiX/'},
    {id: 'apple-iphone-18-pro-max-256-burgundy', name: 'Apple iPhone 18 Pro Max Burgundy, 256 GB', currency: 'KZT',
     price_without_tariff: 909990, price_with_tariff: 910008, installment: {monthly_payment: 75834, months: 12},
     tariff: {minutes_to_other_networks: 60, internet_gb: 10}, qr_data: 'https://activ.kz/shop/shorturl/M9Stxh/'},
    {id: 'apple-airpods-5-white', name: 'Apple AirPods 5 with Wireless Charging Case White', currency: 'KZT',
     price_without_tariff: 95990, price_with_tariff: 96012, installment: {monthly_payment: 8001, months: 12},
     tariff: {minutes_to_other_networks: 60, internet_gb: 10}, qr_data: 'https://activ.kz/shop/shorturl/pdf8dn/'},
  ];

  const templates = [
    {slug: 'mini-qr', name: 'Мини: название + цена + QR', version: 1, width_mm: 55, height_mm: 40, background: '#ffffff',
     border: {color: '#b5b5b5', style: 'dashed', radius_mm: 2},
     elements: [
       {id: 'title', type: 'text', x: 2, y: 2, w: 51, h: 8, bind: 'name', font_size: 7, weight: 500, align: 'left', color: '#111111', fit: 'shrink'},
       {id: 'price', type: 'text', x: 2, y: 28, w: 30, h: 8, template: '{price_with_tariff|money} {currency|symbol}', font_size: 11, weight: 700, color: '#111111'},
       {id: 'qr', type: 'qr', x: 36, y: 17, w: 17, h: 17, bind: 'qr_data', color: '#000000'},
     ]},
    {slug: 'full-installment', name: 'Полный: рассрочка + тариф + QR', version: 1, width_mm: 85, height_mm: 67, background: '#ffffff',
     border: {color: '#b5b5b5', style: 'dashed', radius_mm: 3},
     elements: [
       {id: 'title', type: 'text', x: 2, y: 1.5, w: 81, h: 4, bind: 'name', font_size: 7, weight: 400, align: 'center', color: '#111111', fit: 'shrink'},
       {id: 'plate', type: 'rect', x: 20, y: 6, w: 45, h: 9, fill: '#8b2fc9', radius_mm: 1.5},
       {id: 'installment', type: 'text', x: 20, y: 6, w: 45, h: 9, template: '{installment.monthly_payment|money} x {installment.months}',
        font_size: 16, weight: 700, color: '#ffffff', align: 'center', valign: 'middle'},
       {id: 'price', type: 'text', x: 5, y: 48, w: 25, h: 5, template: '{price_with_tariff|money} {currency|symbol}', font_size: 10, weight: 700, color: '#111111'},
       {id: 'qr', type: 'qr', x: 62, y: 24, w: 17, h: 17, bind: 'qr_data', color: '#000000'},
       {id: 'dot', type: 'circle', x: 2, y: 8, w: 4, h: 4, fill: '#f26f21'},
       {id: 'logo', type: 'image', x: 2, y: 58, w: 10, h: 5, src: 'kcell-text.svg'},
     ]},
    {slug: 'promo-bundle', name: 'Промо: комплект', version: 1, width_mm: 100, height_mm: 70, background: '#f6f0ff',
     border: {color: '#8b5cf6', style: 'solid', radius_mm: 3},
     elements: [
       {id: 'title', type: 'text', x: 4, y: 4, w: 92, h: 10, bind: 'name', font_size: 10, weight: 700, align: 'left', color: '#2b1055', fit: 'shrink'},
       {id: 'price', type: 'text', x: 4, y: 40, w: 60, h: 14, template: '{price_without_tariff|money} {currency|symbol}', font_size: 20, weight: 700, color: '#8b2fc9'},
       {id: 'qr', type: 'qr', x: 72, y: 38, w: 22, h: 22, bind: 'qr_data', color: '#000000'},
     ]},
  ];

  const clone = (x) => JSON.parse(JSON.stringify(x));
  const wait = (v) => new Promise((r) => setTimeout(() => r(v), 80));
  const fail = (status, data) => Promise.reject({status, data});

  // минимальная проверка, чтобы на моке можно было показать ошибки 400 у элементов
  function validate(t) {
    const errors = [];
    if (!t.name) errors.push('name: обязательное поле');
    if (!(t.width_mm > 0) || !(t.height_mm > 0)) errors.push('размер ценника должен быть больше 0');
    (t.elements || []).forEach((e, i) => {
      const at = `elements[${i}] (${e.id})`;
      if (!['text', 'rect', 'circle', 'qr', 'image', 'line'].includes(e.type)) errors.push(`${at}: неизвестный type "${e.type}"`);
      if (!(e.w > 0) || !(e.h > 0)) errors.push(`${at}: w и h должны быть больше 0`);
      if (e.x < 0 || e.y < 0 || e.x + e.w > t.width_mm + 0.001 || e.y + e.h > t.height_mm + 0.001) errors.push(`${at}: выходит за границы ценника`);
      if (e.type === 'text' && !e.bind && !e.template) errors.push(`${at}: нужен bind или template`);
    });
    return errors;
  }

  const pdf = '%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n' +
    '3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>endobj\n' +
    '4 0 obj<</Length 60>>stream\nBT /F1 24 Tf 60 780 Td (Mock PDF: API ne podklyuchen) Tj ET\nendstream endobj\n' +
    '5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF';

  window.MOCK = {
    products,
    // HTML превью строит редактор сам (ED.renderTag), мок отдаёт только данные
    async request(method, url, body) {
      const u = new URL(url, location.origin);
      const p = u.pathname.replace(/\/+$/, '').split('/').filter(Boolean); // api, templates, slug
      if (p[1] === 'products') return wait(clone(products));
      if (p[1] === 'templates') {
        if (!p[2]) {
          if (method === 'GET') return wait(clone(templates));
          const errs = validate(body);
          if (errs.length) return fail(400, {errors: errs});
          if (templates.some((t) => t.slug === body.slug)) return fail(409, {errors: ['slug уже занят']});
          templates.push(clone(body));
          return wait(clone(body));
        }
        if (p[2] === 'import') {
          const errs = validate(body);
          if (errs.length) return fail(400, {errors: errs});
          const t = clone(body);
          const i = templates.findIndex((x) => x.slug === t.slug);
          if (i >= 0) templates[i] = t; else templates.push(t);
          return wait(clone(t));
        }
        const i = templates.findIndex((t) => t.slug === p[2]);
        if (i < 0) return fail(404, {detail: 'Не найдено'});
        if (method === 'GET') return wait(clone(templates[i]));
        if (method === 'DELETE') { templates.splice(i, 1); return wait(null); }
        const errs = validate(body);
        if (errs.length) return fail(400, {errors: errs});
        const t = clone(body);
        t.slug = p[2];
        t.version = templates[i].version + 1;
        templates[i] = t;
        return wait(clone(t));
      }
      if (p[1] === 'print') return wait(new Blob([pdf], {type: 'application/pdf'}));
      return fail(404, {detail: 'mock: нет маршрута ' + url});
    },
  };
})();
