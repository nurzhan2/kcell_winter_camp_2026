// Клиентская копия форматирования (для холста и мок-превью). Источник истины на сервере: core/services/formatting.py
ED.resolve = function (obj, path) {
  return path.split('.').reduce((o, k) => (o == null ? undefined : o[k]), obj);
};

const NB = '\u202f';
const filters = {
  money: (v) => String(Math.round(Number(v))).replace(/\B(?=(\d{3})+(?!\d))/g, NB),
  symbol: (v) => ({KZT: '₸', USD: '$', EUR: '€', RUB: '₽'}[v] || v),
  upper: (v) => String(v).toUpperCase(),
};

ED.fmt = function (tpl, product) {
  return tpl.replace(/\{([^}|]+)(?:\|(\w+))?\}/g, (_, path, f) => {
    const v = ED.resolve(product || {}, path.trim());
    if (v == null) return '';
    return f && filters[f] ? filters[f](v) : v;
  });
};

ED.textOf = function (el, product) {
  if (el.template) return ED.fmt(el.template, product);
  if (el.bind) { const v = ED.resolve(product || {}, el.bind); return v == null ? '' : String(v); }
  return '';
};
