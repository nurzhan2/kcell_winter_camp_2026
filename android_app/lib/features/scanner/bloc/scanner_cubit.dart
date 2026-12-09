import 'package:equatable/equatable.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

import '../../../data/api.dart';
import '../../../data/models.dart';

enum ScanStatus { idle, looking, found, notFound, error }

class ScanState extends Equatable {
  const ScanState({
    this.status = ScanStatus.idle,
    this.code = '',
    this.product,
    this.error,
  });

  final ScanStatus status;
  final String code;
  final Product? product;
  final ApiError? error;

  @override
  List<Object?> get props => [status, code, product, error?.message];
}

class ScannerCubit extends Cubit<ScanState> {
  ScannerCubit(this.api) : super(const ScanState());

  final Api api;

  bool get busy => state.status != ScanStatus.idle;

  Future<void> lookup(String code) async {
    final qr = code.trim();
    if (qr.isEmpty) return;
    emit(ScanState(status: ScanStatus.looking, code: qr));
    try {
      final p = await api.lookup(qr);
      emit(
        ScanState(
          status: p == null ? ScanStatus.notFound : ScanStatus.found,
          code: qr,
          product: p,
        ),
      );
    } on ApiError catch (e) {
      emit(ScanState(status: ScanStatus.error, code: qr, error: e));
    }
  }

  void reset() => emit(const ScanState());
}
