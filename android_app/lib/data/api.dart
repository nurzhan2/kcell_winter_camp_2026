import 'dart:typed_data';

import 'package:dio/dio.dart';

import 'models.dart';
import 'stale_mock.dart';

class ApiError implements Exception {
  ApiError(this.message, {this.offline = false, this.code});

  factory ApiError.from(Object e) {
    if (e is ApiError) return e;
    if (e is! DioException) return ApiError('$e');
    final r = e.response;
    if (r == null) {
      return ApiError('Нет связи с сервером', offline: true);
    }
    final data = r.data;
    if (data is Map && data['errors'] is List) {
      return ApiError((data['errors'] as List).join('\n'), code: r.statusCode);
    }
    return switch (r.statusCode) {
      404 => ApiError('Не найдено', code: 404),
      413 => ApiError('Слишком много ценников за раз', code: 413),
      _ => ApiError('Ошибка сервера (${r.statusCode})', code: r.statusCode),
    };
  }

  final String message;
  final bool offline;
  final int? code;

  @override
  String toString() => message;
}

class Api {
  Api(String base, {Dio? dio})
    : _dio =
          dio ??
          Dio(
            BaseOptions(
              connectTimeout: const Duration(seconds: 5),
              receiveTimeout: const Duration(seconds: 60),
            ),
          ) {
    this.base = base;
  }

  final Dio _dio;

  String get base => _dio.options.baseUrl;
  set base(String v) => _dio.options.baseUrl = normalize(v);

  static String normalize(String v) {
    var s = v.trim();
    if (s.isEmpty) return s;
    if (!s.startsWith('http')) s = 'http://$s';
    while (s.endsWith('/')) {
      s = s.substring(0, s.length - 1);
    }
    return s;
  }

  Future<T> _call<T>(Future<T> Function() f) async {
    try {
      return await f();
    } catch (e) {
      throw ApiError.from(e);
    }
  }

  static List _results(Object? data) =>
      data is Map ? (data['results'] as List? ?? const []) : data as List;

  Future<List<Product>> products({String search = ''}) => _call(() async {
    final r = await _dio.get(
      '/api/products/',
      queryParameters: {'limit': 200, if (search.isNotEmpty) 'search': search},
    );
    return [
      for (final j in _results(r.data)) StaleMock.apply(Product.fromJson(j), j),
    ];
  });

  /// Устаревшие ценники; пока эндпоинта нет (404), берём мок по тому же контракту.
  Future<List<Product>> staleProducts({String search = ''}) async {
    try {
      return await _call(() async {
        final r = await _dio.get(
          '/api/products/stale/',
          queryParameters: {
            'limit': 200,
            if (search.isNotEmpty) 'search': search,
          },
        );
        return [for (final j in _results(r.data)) Product.fromJson(j)];
      });
    } on ApiError catch (e) {
      if (e.code != 404) rethrow;
      return [
        for (final p in await products(search: search))
          if (p.stale != null) p,
      ];
    }
  }

  /// null, если такого QR нет в базе
  Future<Product?> lookup(String qr) async {
    try {
      return await _call(() async {
        final r = await _dio.get(
          '/api/products/lookup/',
          queryParameters: {'qr': qr},
        );
        return StaleMock.apply(Product.fromJson(r.data), r.data as Map);
      });
    } on ApiError catch (e) {
      if (e.code == 404) return null;
      rethrow;
    }
  }

  Future<List<TagTemplate>> templates() => _call(() async {
    final r = await _dio.get('/api/templates/');
    return [for (final j in _results(r.data)) TagTemplate.fromJson(j)];
  });

  Future<String> preview(String slug, String product) => _call(() async {
    final r = await _dio.get<String>(
      '/api/templates/$slug/preview/',
      queryParameters: {'product': product},
      options: Options(responseType: ResponseType.plain),
    );
    return r.data ?? '';
  });

  Future<String> createJob(PrintRequest req) => _call(() async {
    final r = await _dio.post('/api/print-jobs/', data: req.toJson());
    return '${r.data['id']}';
  });

  Future<PrintJob> job(String id) => _call(() async {
    final r = await _dio.get('/api/print-jobs/$id/');
    return PrintJob.fromJson({'id': id, ...r.data});
  });

  Future<List<PrintJob>> jobs() => _call(() async {
    final r = await _dio.get('/api/print-jobs/');
    return [for (final j in _results(r.data)) PrintJob.fromJson(j)];
  });

  // download_url сервер строит от своего хоста (127.0.0.1), поэтому берём путь от base
  Future<Uint8List> pdf(String id) => _call(() async {
    final r = await _dio.get<List<int>>(
      '/api/print-jobs/$id/download/',
      options: Options(responseType: ResponseType.bytes),
    );
    return Uint8List.fromList(r.data!);
  });

  Future<Map<String, dynamic>> health() => _call(() async {
    final r = await _dio.get(
      '/healthz',
      options: Options(receiveTimeout: const Duration(seconds: 5)),
    );
    return (r.data as Map).cast<String, dynamic>();
  });
}
