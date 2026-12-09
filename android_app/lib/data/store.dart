import 'dart:convert';

import 'package:shared_preferences/shared_preferences.dart';

import 'models.dart';

/// Локальные настройки и история заданий (видна офлайн).
class Store {
  Store(this._p);

  static const defaultBase = 'http://10.0.2.2:8000';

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
