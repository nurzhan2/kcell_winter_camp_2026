import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'models.dart';

/// Локальные настройки и история заданий (видна офлайн).
class Store {
  Store(this._p);

  static const emulator = 'http://10.0.2.2:8000';
  static const railway = 'https://web-production-a909e215.up.railway.app';

  // release ставят на реальные телефоны, там нужен публичный сервер
  static const defaultBase = kReleaseMode ? railway : emulator;

  final SharedPreferences _p;

  String get base => _p.getString('base') ?? defaultBase;
  Future<void> setBase(String v) => _p.setString('base', v);

  List<PrintJob> get jobs {
    final raw = _p.getStringList('jobs') ?? const [];
    return [for (final s in raw) PrintJob.fromJson(jsonDecode(s))];
  }

  Future<void> saveJob(PrintJob j) {
    final list = [j, ...jobs.where((x) => x.id != j.id)].take(100);
    return _p.setStringList('jobs', [
      for (final x in list) jsonEncode(x.toJson()),
    ]);
  }
}
