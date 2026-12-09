import 'package:equatable/equatable.dart';

num _n(Object? v) => v is num ? v : num.tryParse('$v') ?? 0;

/// Цены на последнем напечатанном ценнике (old) разошлись с текущими (now).
/// old/new: {price_with_tariff, price_without_tariff, installment}, как в API.
class Stale extends Equatable {
  const Stale({required this.old, required this.now, this.copies = 1});

  static Stale? fromJson(Object? j) => j is Map
      ? Stale(
          old: Prices.fromJson(j['old']),
          now: Prices.fromJson(j['new']),
          copies: j['copies'] == null ? 1 : _n(j['copies']).toInt(),
        )
      : null;

  final Prices old;
  final Prices now;
  final int copies; // столько висит на полке, столько и перепечатать

  @override
  List<Object?> get props => [old, now, copies];
}

class Prices extends Equatable {
  const Prices({
    this.price = 0,
    this.base = 0,
    this.monthly = 0,
    this.months = 0,
  });

  factory Prices.fromJson(Object? j) {
    final m = j is Map ? j : const {};
    final inst = m['installment'] is Map ? m['installment'] as Map : const {};
    return Prices(
      price: _n(m['price_with_tariff']),
      base: _n(m['price_without_tariff']),
      monthly: _n(inst['monthly_payment']),
      months: _n(inst['months']).toInt(),
    );
  }

  final num price;
  final num base;
  final num monthly;
  final int months;

  @override
  List<Object?> get props => [price, base, monthly, months];
}

class Product extends Equatable {
  const Product({
    required this.id,
    required this.name,
    this.currency = 'KZT',
    this.price = 0,
    this.priceBase = 0,
    this.monthly = 0,
    this.months = 0,
    this.minutes = 0,
    this.gb = 0,
    this.qr = '',
    this.stale,
  });

  // API отдаёт {id, name, ..., data: {...}}; samples/products.json плоский
  factory Product.fromJson(Map<String, dynamic> j) {
    final d = (j['data'] as Map?)?.cast<String, dynamic>() ?? j;
    final inst = (d['installment'] as Map?) ?? const {};
    final tariff = (d['tariff'] as Map?) ?? const {};
    return Product(
      id: '${j['id'] ?? d['id']}',
      name: '${j['name'] ?? d['name']}',
      currency: '${d['currency'] ?? 'KZT'}',
      price: _n(d['price_with_tariff']),
      priceBase: _n(d['price_without_tariff']),
      monthly: _n(inst['monthly_payment']),
      months: _n(inst['months']).toInt(),
      minutes: _n(tariff['minutes_to_other_networks']).toInt(),
      gb: _n(tariff['internet_gb']).toInt(),
      qr: '${j['qr_data'] ?? d['qr_data'] ?? ''}',
      stale: Stale.fromJson(j['stale'] ?? d['stale']),
    );
  }

  final String id;
  final String name;
  final String currency;
  final num price;
  final num priceBase;
  final num monthly;
  final int months;
  final int minutes;
  final int gb;
  final String qr;
  final Stale? stale;

  Product withStale(Stale? s) => Product(
    id: id,
    name: name,
    currency: currency,
    price: price,
    priceBase: priceBase,
    monthly: monthly,
    months: months,
    minutes: minutes,
    gb: gb,
    qr: qr,
    stale: s,
  );

  bool get hasInstallment => months > 0 && monthly > 0;

  @override
  List<Object?> get props => [
    id,
    name,
    price,
    priceBase,
    monthly,
    months,
    stale,
  ];
}

class TagTemplate extends Equatable {
  const TagTemplate({
    required this.slug,
    required this.name,
    required this.width,
    required this.height,
    this.version = 1,
  });

  factory TagTemplate.fromJson(Map<String, dynamic> j) => TagTemplate(
    slug: '${j['slug']}',
    name: '${j['name'] ?? j['slug']}',
    width: _mm(j['width_mm'] ?? j['width']),
    height: _mm(j['height_mm'] ?? j['height']),
    version: _n(j['version']).toInt(),
  );

  final String slug;
  final String name;
  final double width;
  final double height;
  final int version;

  String get size => '${_fmt(width)}×${_fmt(height)} мм';

  @override
  List<Object?> get props => [slug, version];
}

double _mm(Object? v) {
  if (v is num) return v.toDouble();
  final s = '$v'.trim();
  final x = double.tryParse(s.replaceAll(RegExp('[a-z ]'), '')) ?? 0;
  return s.endsWith('cm') ? x * 10 : x;
}

String _fmt(double v) => v == v.roundToDouble() ? '${v.toInt()}' : '$v';

enum JobStatus { queued, running, done, failed }

class PrintJob extends Equatable {
  const PrintJob({
    required this.id,
    this.status = JobStatus.queued,
    this.template = '',
    this.name = '',
    this.pages = 0,
    this.tags = 0,
    this.durationMs = 0,
    this.error = '',
    this.created,
  });

  factory PrintJob.fromJson(Map<String, dynamic> j) => PrintJob(
    id: '${j['id']}',
    status: parseStatus('${j['status']}'),
    template: '${j['template'] ?? ''}',
    name: '${j['template_name'] ?? ''}',
    pages: _n(j['pages']).toInt(),
    tags: _n(j['tags']).toInt(),
    durationMs: _n(j['duration_ms']).toInt(),
    error: '${j['error'] ?? ''}',
    created: DateTime.tryParse('${j['created_at']}')?.toLocal(),
  );

  static JobStatus parseStatus(String s) => switch (s) {
    'done' ||
    'finished' ||
    'success' ||
    'ready' ||
    'completed' => JobStatus.done,
    'failed' || 'error' => JobStatus.failed,
    'running' || 'started' || 'rendering' || 'processing' => JobStatus.running,
    _ => JobStatus.queued,
  };

  final String id;
  final JobStatus status;
  final String template;
  final String name; // название шаблона, знает только телефон
  final int pages;
  final int tags;
  final int durationMs;
  final String error;
  final DateTime? created;

  bool get finished => status == JobStatus.done || status == JobStatus.failed;

  String get title =>
      name.isNotEmpty ? name : (template.isNotEmpty ? template : 'Без шаблона');

  /// Серверная запись + то, что знает только телефон (сервер отдаёт tags после рендера).
  PrintJob merge(PrintJob? local) => local == null
      ? this
      : PrintJob(
          id: id,
          status: status,
          template: template.isEmpty ? local.template : template,
          name: name.isEmpty ? local.name : name,
          pages: pages,
          tags: tags == 0 ? local.tags : tags,
          durationMs: durationMs,
          error: error,
          created: created ?? local.created,
        );

  Map<String, dynamic> toJson() => {
    'id': id,
    'status': status.name,
    'template': template,
    'template_name': name,
    'pages': pages,
    'tags': tags,
    'duration_ms': durationMs,
    'error': error,
    'created_at': created?.toUtc().toIso8601String(),
  };

  @override
  List<Object?> get props => [
    id,
    status,
    template,
    name,
    pages,
    tags,
    durationMs,
    error,
    created,
  ];
}

class PrintRequest extends Equatable {
  const PrintRequest({
    required this.template,
    required this.items,
    this.page = 'A4',
    this.cutMarks = true,
  });

  final String template;
  final Map<String, int> items; // product id -> copies
  final String page;
  final bool cutMarks;

  int get total => items.values.fold(0, (a, b) => a + b);

  Map<String, dynamic> toJson() => {
    'template': template,
    'items': [
      for (final e in items.entries) {'product': e.key, 'copies': e.value},
    ],
    'page': page,
    'margin_mm': 8,
    'gap_mm': 2,
    'cut_marks': cutMarks,
  };

  @override
  List<Object?> get props => [template, items, page, cutMarks];
}
