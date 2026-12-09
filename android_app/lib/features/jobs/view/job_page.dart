import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:printing/printing.dart';
import 'package:share_plus/share_plus.dart';

import '../../../app/theme.dart';
import '../../../app/widgets.dart';
import '../../../data/api.dart';
import '../../../data/format.dart' as f;
import '../../../data/models.dart';
import '../../../data/store.dart';
import '../bloc/job_cubit.dart';

class JobPage extends StatelessWidget {
  const JobPage({super.key, required this.id, this.printNow = false});

  final String id;
  final bool printNow;

  @override
  Widget build(BuildContext context) => BlocProvider(
    create: (c) => JobCubit(c.read<Api>(), c.read<Store>(), id)..start(),
    child: JobView(printNow: printNow),
  );
}

Future<void> printPdf(BuildContext context) async {
  final c = context.read<JobCubit>();
  HapticFeedback.mediumImpact();
  await Printing.layoutPdf(
    onLayout: (_) async => c.state.pdf!,
    name: c.fileName,
  );
}

class JobView extends StatefulWidget {
  const JobView({super.key, this.printNow = false});

  final bool printNow;

  @override
  State<JobView> createState() => _JobViewState();
}

class _JobViewState extends State<JobView> {
  bool _printed = false;

  Future<void> _share() async {
    final c = context.read<JobCubit>();
    final j = c.state.job;
    await SharePlus.instance.share(
      ShareParams(
        files: [XFile(c.state.file!.path, mimeType: 'application/pdf')],
        fileNameOverrides: [c.fileName],
        text: j == null
            ? null
            : 'Ценники: ${j.tags} шт., ${j.pages} ${f.plural(j.pages, 'лист', 'листа', 'листов')}',
      ),
    );
  }

  Future<void> _save() async {
    final path = await context.read<JobCubit>().save();
    if (mounted) snack(context, 'Сохранено: $path');
  }

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    return BlocConsumer<JobCubit, JobState>(
      listenWhen: (a, b) => a.phase != b.phase,
      listener: (context, s) {
        if (s.phase == Phase.ready) {
          HapticFeedback.lightImpact();
          if (widget.printNow && !_printed) {
            _printed = true;
            printPdf(context);
          }
        }
      },
      builder: (context, s) {
        final j = s.job;
        return Scaffold(
          appBar: AppBar(
            title: const Text('Ценники PDF'),
            bottom: j == null
                ? null
                : PreferredSize(
                    preferredSize: const Size.fromHeight(32),
                    child: _Summary(job: j, phase: s.phase),
                  ),
          ),
          body: switch (s.phase) {
            Phase.waiting || Phase.downloading => _Progress(state: s),
            Phase.ready => PdfPreview(
              build: (_) async => s.pdf!,
              useActions: false,
              canDebug: false,
              maxPageWidth: 640,
              pdfFileName: context.read<JobCubit>().fileName,
              scrollViewDecoration: BoxDecoration(
                color: t.colorScheme.surfaceContainerLowest,
              ),
              pdfPreviewPageDecoration: BoxDecoration(
                color: Colors.white,
                border: Border.all(color: t.colorScheme.outlineVariant),
              ),
            ),
            Phase.failed => MessageView(
              icon: Icons.error_outline_rounded,
              title: 'Сервер не смог собрать PDF',
              text: j?.error.isNotEmpty == true ? j!.error : null,
            ),
            Phase.error => MessageView.error(
              s.error!.message,
              offline: s.error!.offline,
              onRetry: context.read<JobCubit>().start,
            ),
          },
          bottomNavigationBar: s.phase != Phase.ready
              ? null
              : Material(
                  color: t.colorScheme.surface,
                  child: SafeArea(
                    top: false,
                    child: Container(
                      decoration: BoxDecoration(
                        border: Border(
                          top: BorderSide(color: t.colorScheme.outlineVariant),
                        ),
                      ),
                      padding: const EdgeInsets.all(12),
                      child: Row(
                        children: [
                          Tooltip(
                            message: 'Сохранить в «Загрузки»',
                            child: OutlinedButton(
                              style: OutlinedButton.styleFrom(
                                minimumSize: const Size(48, 48),
                                padding: EdgeInsets.zero,
                              ),
                              onPressed: _save,
                              child: const Icon(Icons.download_rounded),
                            ),
                          ),
                          const SizedBox(width: 8),
                          Expanded(
                            child: OutlinedButton.icon(
                              onPressed: _share,
                              icon: const Icon(Icons.share_rounded),
                              label: const Text('Поделиться'),
                            ),
                          ),
                          const SizedBox(width: 8),
                          Expanded(
                            child: FilledButton.icon(
                              onPressed: () => printPdf(context),
                              icon: const Icon(Icons.print_rounded),
                              label: const Text('Печать'),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
        );
      },
    );
  }
}

class _Summary extends StatelessWidget {
  const _Summary({required this.job, required this.phase});

  final PrintJob job;
  final Phase phase;

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    final parts = [
      job.title,
      if (job.tags > 0)
        '${f.money(job.tags)} ${f.plural(job.tags, 'ценник', 'ценника', 'ценников')}',
      if (job.pages > 0)
        '${f.money(job.pages)} ${f.plural(job.pages, 'лист', 'листа', 'листов')}',
      if (job.durationMs > 0) '${(job.durationMs / 1000).toStringAsFixed(1)} с',
    ];
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 0, 16, 8),
      child: Row(
        children: [
          Expanded(
            child: Text(
              parts.join(' · '),
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: t.textTheme.bodySmall!.copyWith(
                color: t.colorScheme.onSurfaceVariant,
                fontFeatures: tabular,
              ),
            ),
          ),
          jobBadge(job.status),
        ],
      ),
    );
  }
}

Widget jobBadge(JobStatus s) => switch (s) {
  JobStatus.done => const StatusBadge('Готово', color: Brand.lime),
  JobStatus.failed => const StatusBadge(
    'Ошибка',
    color: Brand.crimson,
    onColor: Colors.white,
  ),
  JobStatus.running => const StatusBadge(
    'Рендер',
    color: Brand.orange,
    onColor: Colors.white,
  ),
  JobStatus.queued => const StatusBadge(
    'В очереди',
    color: Brand.orange,
    onColor: Colors.white,
  ),
};

/// Живой прогресс: шаги задания и секундомер.
class _Progress extends StatefulWidget {
  const _Progress({required this.state});

  final JobState state;

  @override
  State<_Progress> createState() => _ProgressState();
}

class _ProgressState extends State<_Progress> {
  final _watch = Stopwatch()..start();
  late final Timer _tick;

  @override
  void initState() {
    super.initState();
    _tick = Timer.periodic(
      const Duration(milliseconds: 100),
      (_) => setState(() {}),
    );
  }

  @override
  void dispose() {
    _tick.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    final s = widget.state;
    // активный шаг: 0 отправка, 1 рендер на сервере, 2 загрузка
    final step = s.phase == Phase.downloading ? 2 : (s.job == null ? 0 : 1);
    final tags = s.job?.tags ?? 0;
    final steps = [
      'Задание принято',
      'Вёрстка ${tags > 0 ? '$tags ${f.plural(tags, 'ценника', 'ценников', 'ценников')}' : 'ценников'} и рендер PDF',
      'Загрузка PDF на телефон',
    ];
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Row(
          crossAxisAlignment: CrossAxisAlignment.baseline,
          textBaseline: TextBaseline.alphabetic,
          children: [
            Expanded(
              child: Text('Формируем PDF', style: t.textTheme.titleLarge),
            ),
            Text(
              '${(_watch.elapsedMilliseconds / 1000).toStringAsFixed(1)} с',
              style: t.textTheme.titleMedium!.copyWith(
                fontFeatures: tabular,
                color: t.colorScheme.onSurfaceVariant,
              ),
            ),
          ],
        ),
        const SizedBox(height: 16),
        ClipRRect(
          borderRadius: BorderRadius.circular(4),
          child: LinearProgressIndicator(
            minHeight: 6,
            value: step == 0 ? null : (step + .5) / 3,
          ),
        ),
        const SizedBox(height: 24),
        for (final (i, text) in steps.indexed)
          SizedBox(
            height: 48,
            child: Row(
              children: [
                SizedBox.square(
                  dimension: 24,
                  child: i < step
                      ? Icon(
                          Icons.check_circle_rounded,
                          color: t.colorScheme.primary,
                        )
                      : i == step
                      ? const Padding(
                          padding: EdgeInsets.all(3),
                          child: CircularProgressIndicator(strokeWidth: 2.5),
                        )
                      : Icon(
                          Icons.radio_button_unchecked_rounded,
                          color: t.colorScheme.outlineVariant,
                        ),
                ),
                const SizedBox(width: 12),
                Text(text, style: t.textTheme.bodyLarge),
              ],
            ),
          ),
      ],
    );
  }
}
