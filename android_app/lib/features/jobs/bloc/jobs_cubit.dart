import 'package:equatable/equatable.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

import '../../../data/api.dart';
import '../../../data/models.dart';
import '../../../data/store.dart';

class JobsState extends Equatable {
  const JobsState({
    this.loading = true,
    this.jobs = const [],
    this.names = const {},
    this.error,
  });

  final bool loading;
  final List<PrintJob> jobs;
  final Map<String, String> names; // slug -> название шаблона
  final ApiError? error;

  @override
  List<Object?> get props => [loading, jobs, names, error?.message];
}

/// История: локальные задания видны сразу и офлайн, серверные подмешиваются.
class JobsCubit extends Cubit<JobsState> {
  JobsCubit(this.api, this.store) : super(JobsState(jobs: store.jobs));

  final Api api;
  final Store store;

  Future<void> load() async {
    emit(JobsState(jobs: store.jobs, names: state.names));
    try {
      final server = await api.jobs();
      final names = {for (final t in await api.templates()) t.slug: t.name};
      final byId = {for (final j in store.jobs) j.id: j};
      for (final j in server) {
        final local = byId[j.id];
        byId[j.id] = j.tags == 0 && local != null
            ? PrintJob(
                id: j.id,
                status: j.status,
                template: j.template,
                tags: local.tags,
                created: j.created ?? local.created,
              )
            : j;
      }
      final all = byId.values.toList()
        ..sort(
          (a, b) =>
              (b.created ?? DateTime(0)).compareTo(a.created ?? DateTime(0)),
        );
      if (!isClosed) emit(JobsState(loading: false, jobs: all, names: names));
    } on ApiError catch (e) {
      if (!isClosed) {
        emit(
          JobsState(
            loading: false,
            jobs: store.jobs,
            names: state.names,
            error: e,
          ),
        );
      }
    }
  }
}
