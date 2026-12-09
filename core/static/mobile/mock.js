// Мок API по agents/CONTRACT.md. По умолчанию выключен: реальный API.
// Включить мок: /m/?mock=1 (запоминается), вернуть API: /m/?mock=0
(function () {
  const q = new URLSearchParams(location.search).get('mock');
  if (q !== null) localStorage.setItem('mock', q);
  window.USE_MOCK = (localStorage.getItem('mock') ?? '0') === '1';

  const P = (id, name, price, pay, months, qr) => ({
    id, name, currency: 'KZT', price_without_tariff: price, price_with_tariff: price + 6,
    installment: { monthly_payment: pay, months },
    tariff: { minutes_to_other_networks: 60, internet_gb: 10 }, qr_data: qr
  });
  const products = [
    P('samsung-galaxy-s25-fe-128-white', 'Samsung Galaxy S25 FE 5G White, 128 GB', 414990, 69166, 6, 'https://activ.kz/shop/shorturl/yvFZiX/'),
    P('apple-iphone-18-pro-max-256-burgundy', 'Apple iPhone 18 Pro Max Burgundy, 256 GB', 909990, 75834, 12, 'https://activ.kz/shop/shorturl/M9Stxh/'),
    P('apple-airpods-5-white', 'Apple AirPods 5 with Wireless Charging Case White', 95990, 8001, 12, 'https://activ.kz/shop/shorturl/pdf8dn/')
  ];
  const templates = [
    { slug: 'mini-qr', name: 'Мини: цена + QR', version: 1, width_mm: 40, height_mm: 30 },
    { slug: 'full-installment', name: 'Полный: рассрочка + тариф + QR', version: 1, width_mm: 85, height_mm: 67 },
    { slug: 'promo-bundle', name: 'Промо: комплект', version: 1, width_mm: 85, height_mm: 67 }
  ];
  const jobs = {};
  const money = n => String(n).replace(/\B(?=(\d{3})+$)/g, ' ');

  function pdfBlob(text) {
    const s = `%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n` +
      `3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>endobj\n` +
      `4 0 obj<</Length ${text.length + 40}>>stream\nBT /F1 20 Tf 60 780 Td (${text}) Tj ET\nendstream endobj\n` +
      `5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF`;
    return new Blob([s], { type: 'application/pdf' });
  }
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const err = (status, body) => Object.assign(new Error(body.detail || 'error'), { status, body });

  window.mockApi = async function (path, opts = {}) {
    await wait(250);
    const u = new URL(path, location.origin);
    const p = u.pathname, method = (opts.method || 'GET').toUpperCase();
    if (p === '/api/products/lookup/') {
      const hit = products.find(x => x.qr_data === u.searchParams.get('qr'));
      if (!hit) throw err(404, { detail: 'Not found' });
      return hit;
    }
    if (p === '/api/products/') return products;
    if (p === '/api/templates/') return templates;
    let m = p.match(/^\/api\/templates\/([^/]+)\/preview\/$/);
    if (m) {
      const pr = products.find(x => x.id === u.searchParams.get('product')) || products[0];
      return { html: `<body style="margin:0;font:14px sans-serif;display:grid;place-items:center;height:100vh;text-align:center;border:2px dashed #bbb"><div><div style="font-size:12px">${pr.name}</div><div style="background:#8b2fc9;color:#fff;font-weight:700;font-size:26px;padding:6px 16px;border-radius:6px;margin:8px">${money(pr.installment.monthly_payment)} x ${pr.installment.months}</div><b>${money(pr.price_with_tariff)} ₸</b></div></body>` };
    }
    if (p === '/api/print-jobs/' && method === 'POST') {
      const body = JSON.parse(opts.body);
      const id = 'mock-' + Date.now();
      const tags = body.items.reduce((s, i) => s + i.copies, 0);
      jobs[id] = { t0: Date.now(), tags, pages: Math.ceil(tags / 8), url: URL.createObjectURL(pdfBlob('Kcell price tags (mock): ' + tags)) };
      return { id, status: 'queued' };
    }
    m = p.match(/^\/api\/print-jobs\/([^/]+)\/$/);
    if (m) {
      const j = jobs[m[1]];
      if (!j) throw err(404, { detail: 'Not found' });
      const el = Date.now() - j.t0;
      if (el < 1000) return { status: 'queued' };
      if (el < 2500) return { status: 'running' };
      return { status: 'done', pages: j.pages, tags: j.tags, duration_ms: 1400, download_url: j.url };
    }
    throw err(404, { detail: 'mock: no route ' + p });
  };
})();
