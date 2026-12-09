import 'package:equatable/equatable.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

import '../../../data/api.dart';
import '../../../data/store.dart';

enum Health { unknown, checking, ok, fail }

class SettingsState extends Equatable {
  const SettingsState({
    required this.base,
    this.health = Health.unknown,
    this.info = const {},
    this.error,
  });

  final String base;
  final Health health;
  final Map<String, dynamic> info;
  final String? error;

  @override
  List<Object?> get props => [base, health, info, error];
}

class SettingsCubit extends Cubit<SettingsState> {
  SettingsCubit(this.api, this.store) : super(SettingsState(base: api.base));

  final Api api;
  final Store store;

  Future<void> save(String url) async {
    final v = Api.normalize(url);
    if (v.isEmpty) return;
    api.base = v;
    await store.setBase(v);
    emit(SettingsState(base: v));
    await check();
  }

  Future<void> check() async {
    emit(SettingsState(base: state.base, health: Health.checking));
    try {
      final info = await api.health();
      emit(SettingsState(base: state.base, health: Health.ok, info: info));
    } on ApiError catch (e) {
      emit(
        SettingsState(base: state.base, health: Health.fail, error: e.message),
      );
    }
  }
}
