import 'package:equatable/equatable.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

import '../../../data/api.dart';
import '../../../data/models.dart';

enum Load { loading, ready, error }

class ProductsState extends Equatable {
  const ProductsState({
    this.load = Load.loading,
    this.items = const [],
    this.query = '',
    this.error,
  });

  final Load load;
  final List<Product> items;
  final String query;
  final ApiError? error;

  ProductsState copy({
    Load? load,
    List<Product>? items,
    String? query,
    ApiError? error,
  }) => ProductsState(
    load: load ?? this.load,
    items: items ?? this.items,
    query: query ?? this.query,
    error: error,
  );

  @override
  List<Object?> get props => [load, items, query, error?.message];
}

class ProductsCubit extends Cubit<ProductsState> {
  ProductsCubit(this.api) : super(const ProductsState());

  final Api api;
  int _seq = 0;

  Future<void> load({String? query}) async {
    final q = query ?? state.query;
    final seq = ++_seq;
    // при поиске оставляем старый список на экране, без мигания skeleton
    emit(
      state.copy(
        load: state.items.isEmpty ? Load.loading : state.load,
        query: q,
      ),
    );
    try {
      final items = await api.products(search: q);
      if (seq == _seq) emit(state.copy(load: Load.ready, items: items));
    } on ApiError catch (e) {
      if (seq == _seq) emit(state.copy(load: Load.error, error: e));
    }
  }
}
