import 'dart:io';
import 'dart:typed_data';

import 'package:equatable/equatable.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:path_provider/path_provider.dart';

import '../../../data/api.dart';
import '../../../data/models.dart';
import '../../../data/store.dart';

enum Phase { waiting, downloading, ready, failed, error }

class JobState extends Equatable {
  const JobState({
    this.phase = Phase.waiting,
    this.job,
    this.pdf,
    this.file,
    this.error,
  });

  final Phase phase;
  final PrintJob? job;
  final Uint8List? pdf;
  final File? file;
  final ApiError? error;

  JobState copy({
    Phase? phase,
    PrintJob? job,
    Uint8List? pdf,
    File? file,
    ApiError? error,
  }) => JobState(
    phase: phase ?? this.phase,
    job: job ?? this.job,
    pdf: pdf ?? this.pdf,
    file: file ?? this.file,
    error: error,
  );

  @override
  List<Object?> get props => [
    phase,
    job,
    pdf?.length,
    file?.path,
    error?.message,
  ];
}

/// Опрашивает задание до готовности и скачивает PDF.
class JobCubit extends Cubit<JobState> {
  JobCubit(
    this.api,
    this.store,
    this.id, {
    this.every = const Duration(milliseconds: 500),
  }) : super(JobState(job: store.jobs.where((j) => j.id == id).firstOrNull));

  final Api api;
  final Store store;
  final String id;
  final Duration every;

  Future<void> start() async {
    emit(state.copy(phase: Phase.waiting));
    try {
      while (!isClosed) {
        final local = state.job;
        var job = await api.job(id);
        // сервер не знает, сколько ценников ушло, пока не закончил
        if (job.tags == 0 && local != null) {
          job = PrintJob(
            id: job.id,
            status: job.status,
            template: job.template.isEmpty ? local.template : job.template,
            tags: local.tags,
            created: job.created ?? local.created,
          );
        }
        if (isClosed) return;
        await store.saveJob(job);
        emit(state.copy(phase: Phase.waiting, job: job));
        if (job.status == JobStatus.failed) {
          return emit(state.copy(phase: Phase.failed));
        }
        if (job.status == JobStatus.done) return await _download();
        await Future.delayed(every);
      }
    } on ApiError catch (e) {
      if (!isClosed) emit(state.copy(phase: Phase.error, error: e));
    }
  }

  Future<void> _download() async {
    emit(state.copy(phase: Phase.downloading));
    final dir = Directory(
      '${(await getApplicationDocumentsDirectory()).path}/pdf',
    );
    final file = File('${dir.path}/$id.pdf');
    final Uint8List bytes;
    if (await file.exists()) {
      bytes = await file.readAsBytes();
    } else {
      bytes = await api.pdf(id);
      await dir.create(recursive: true);
      await file.writeAsBytes(bytes);
    }
    if (!isClosed) emit(state.copy(phase: Phase.ready, pdf: bytes, file: file));
  }

  String get fileName => 'kcell-tsenniki-${id.split('-').first}.pdf';

  /// Кладёт PDF в «Загрузки»; если нельзя, в папку приложения. Возвращает путь.
  Future<String> save() async {
    final bytes = state.pdf!;
    for (final dir in [
      '/storage/emulated/0/Download',
      (await getExternalStorageDirectory())?.path,
    ]) {
      if (dir == null) continue;
      try {
        final f = File('$dir/$fileName');
        await f.writeAsBytes(bytes);
        return f.path;
      } on FileSystemException {
        continue;
      }
    }
    return state.file!.path;
  }
}
