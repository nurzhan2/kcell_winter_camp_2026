import 'package:equatable/equatable.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

import '../../../data/models.dart';

class Line extends Equatable {
  const Line(this.product, this.copies);

  final Product product;
  final int copies;

  @override
  List<Object?> get props => [product, copies];
}

/// Пачка на печать: общая для сканера, списка товаров и экрана печати.
class SelectionCubit extends Cubit<List<Line>> {
  SelectionCubit() : super(const []);

  static const maxCopies = 99;

  int get total => state.fold(0, (a, l) => a + l.copies);
  bool has(String id) => state.any((l) => l.product.id == id);
  int copiesOf(String id) =>
      state.where((l) => l.product.id == id).firstOrNull?.copies ?? 0;

  void add(Product p, [int copies = 1]) {
    if (has(p.id)) return setCopies(p.id, copiesOf(p.id) + copies);
    emit([...state, Line(p, copies)]);
  }

  void toggle(Product p) => has(p.id) ? remove(p.id) : add(p);

  void remove(String id) => emit([
    for (final l in state)
      if (l.product.id != id) l,
  ]);

  void setCopies(String id, int n) {
    if (n <= 0) return remove(id);
    final c = n.clamp(1, maxCopies);
    emit([for (final l in state) l.product.id == id ? Line(l.product, c) : l]);
  }

  void clear() => emit(const []);
}
