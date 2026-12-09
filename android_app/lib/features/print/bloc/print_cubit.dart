import 'package:equatable/equatable.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

import '../../../data/api.dart';
import '../../../data/models.dart';
import '../../../data/store.dart';
import '../../products/bloc/products_cubit.dart' show Load;

/// Шаблон, выбранный на главной в ленте «Продолжить».
final preferredTemplate = ValueNotifier<String?>(null);

const pages = {
  'A4': (210.0, 297.0),
  'A5': (148.0, 210.0),
  'Letter': (215.9, 279.4),
};

/// Сколько ценников влезает на лист (та же формула, что в core/services/layout.py).
int perPage(TagTemplate t, String page, {double margin = 8, double gap = 2}) {
  final (w, h) = pages[page]!;
  if (t.width <= 0 || t.height <= 0) return 0;
  final cols = ((w - 2 * margin + gap) / (t.width + gap)).floor();
  final rows = ((h - 2 * margin + gap) / (t.height + gap)).floor();
  return cols < 1 || rows < 1 ? 0 : cols * rows;
}

class PrintState extends Equatable {
  const PrintState({
    this.load = Load.loading,
    this.templates = const [],
    this.slug,
    this.page = 'A4',
    this.cutMarks = true,
    this.sending = false,
    this.error,
  });

  final Load load;
  final List<TagTemplate> templates;
  final String? slug;
  final String page;
  final bool cutMarks;
  final bool sending;
  final ApiError? error;

  TagTemplate? get template =>
      templates.where((t) => t.slug == slug).firstOrNull;

  PrintState copy({
    Load? load,
    List<TagTemplate>? templates,
    String? slug,
    String? page,
    bool? cutMarks,
    bool? sending,
    ApiError? error,
  }) => PrintState(
    load: load ?? this.load,
    templates: templates ?? this.templates,
    slug: slug ?? this.slug,
    page: page ?? this.page,
    cutMarks: cutMarks ?? this.cutMarks,
    sending: sending ?? this.sending,
    error: error,
  );

  @override
  List<Object?> get props => [
    load,
    templates,
    slug,
    page,
    cutMarks,
    sending,
    error?.message,
  ];
}

class PrintCubit extends Cubit<PrintState> {
  PrintCubit(this.api, this.store) : super(const PrintState());

  final Api api;
  final Store store;

  Future<void> load() async {
    emit(state.copy(load: Load.loading));
    try {
      final list = await api.templates();
      final keep = list.any((t) => t.slug == state.slug);
      // по умолчанию полный ценник с рассрочкой, если он есть
      final want = preferredTemplate.value ?? 'full-installment';
      final def =
          list.where((t) => t.slug == want).firstOrNull ?? list.firstOrNull;
      emit(
        state.copy(
          load: Load.ready,
          templates: list,
          slug: keep ? state.slug : def?.slug,
        ),
      );
    } on ApiError catch (e) {
      emit(state.copy(load: Load.error, error: e));
    }
  }

  void pick(String slug) => emit(state.copy(slug: slug));
  void setPage(String p) => emit(state.copy(page: p));
  void setCutMarks(bool v) => emit(state.copy(cutMarks: v));

  /// Создаёт задание; возвращает его id или null при ошибке (она в state.error).
  Future<String?> submit(Map<String, int> items) async {
    final slug = state.slug;
    if (slug == null || items.isEmpty) return null;
    emit(state.copy(sending: true));
    final req = PrintRequest(
      template: slug,
      items: items,
      page: state.page,
      cutMarks: state.cutMarks,
    );
    try {
      final id = await api.createJob(req);
      await store.saveJob(
        PrintJob(
          id: id,
          template: slug,
          name: state.template?.name ?? '',
          tags: req.total,
          created: DateTime.now(),
        ),
      );
      emit(state.copy(sending: false));
      return id;
    } on ApiError catch (e) {
      emit(state.copy(sending: false, error: e));
      return null;
    }
  }
}
