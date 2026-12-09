import 'package:equatable/equatable.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

import '../../../data/api.dart';
import '../../../data/models.dart';
import '../../../data/store.dart';

class HomeState extends Equatable {
  const HomeState({this.loading = true, this.recent = const [], this.stale});

  final bool loading;
  final List<TagTemplate> recent; // недавно использованные шаблоны первыми
  final int? stale; // null: не удалось узнать

  @override
  List<Object?> get props => [loading, recent, stale];
}

class HomeCubit extends Cubit<HomeState> {
  HomeCubit(this.api, this.store) : super(const HomeState());

  final Api api;
  final Store store;

  Future<void> load() async {
    var recent = const <TagTemplate>[];
    int? stale;
    try {
      final used = [for (final j in store.jobs) j.template];
      int rank(TagTemplate t) {
        final i = used.indexOf(t.slug);
        return i < 0 ? 1 << 20 : i;
      }

      recent = (await api.templates())
        ..sort((a, b) => rank(a).compareTo(rank(b)));
    } on ApiError {
      // офлайн: лента просто пустая
    }
    try {
      stale = (await api.staleProducts()).length;
    } on ApiError {
      stale = null;
    }
    if (!isClosed) {
      emit(HomeState(loading: false, recent: recent, stale: stale));
    }
  }
}
