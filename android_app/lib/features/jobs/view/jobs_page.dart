import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';

import '../../../app/router.dart';
import '../../../app/theme.dart';
import '../../../app/widgets.dart';
import '../../../data/api.dart';
import '../../../data/format.dart' as f;
import '../../../data/models.dart';
import '../../../data/store.dart';
import '../bloc/jobs_cubit.dart';
import 'job_page.dart' show jobBadge;

class JobsPage extends StatelessWidget {
  const JobsPage({super.key});

  @override
  Widget build(BuildContext context) => BlocProvider(
    create: (c) => JobsCubit(c.read<Api>(), c.read<Store>())..load(),
    child: const JobsView(),
  );
}

class JobsView extends StatefulWidget {
  const JobsView({super.key});

  @override
  State<JobsView> createState() => _JobsViewState();
}

class _JobsViewState extends State<JobsView> {
  @override
  void initState() {
    super.initState();
    tab.addListener(_onTab);
  }

  @override
  void dispose() {
    tab.removeListener(_onTab);
    super.dispose();
  }

  // вкладка живёт в IndexedStack: обновляем при каждом заходе
  void _onTab() {
    if (tab.value == Tabs.jobs) context.read<JobsCubit>().load();
  }

  @override
  Widget build(BuildContext context) {
    final s = context.watch<JobsCubit>().state;
    final cubit = context.read<JobsCubit>();
    return Scaffold(
      appBar: AppBar(title: const Text('Задания')),
      body: RefreshIndicator(
        onRefresh: cubit.load,
        child: s.jobs.isEmpty
            ? ListView(
                children: [
                  if (s.loading)
                    for (var i = 0; i < 6; i++) BoneRow(wide: i.isOdd)
                  else if (s.error != null)
                    MessageView.error(
                      s.error!.message,
                      offline: s.error!.offline,
                      onRetry: cubit.load,
                    )
                  else
                    MessageView(
                      icon: Icons.receipt_long_outlined,
                      title: 'Заданий пока нет',
                      text: 'Сформируйте PDF на вкладке «Товары» или через сканер',
                      action: 'К товарам',
                      onAction: () => context.go('/products'),
                    ),
                ],
              )
            : ListView.separated(
                itemCount: s.jobs.length + (s.error != null ? 1 : 0),
                separatorBuilder: (_, _) => const Divider(indent: 16),
                itemBuilder: (_, i) {
                  if (s.error != null && i == 0) {
                    return _OfflineBanner(onRetry: cubit.load);
                  }
                  final j = s.jobs[i - (s.error != null ? 1 : 0)];
                  return Appear(
                    index: i,
                    child: JobRow(job: j, name: s.names[j.template] ?? j.title),
                  );
                },
              ),
      ),
    );
  }
}

class _OfflineBanner extends StatelessWidget {
  const _OfflineBanner({required this.onRetry});

  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    return ListTile(
      leading: Icon(
        Icons.cloud_off_rounded,
        color: t.colorScheme.onSurfaceVariant,
      ),
      title: const Text('Офлайн: показана история с телефона'),
      trailing: TextButton(onPressed: onRetry, child: const Text('Повторить')),
    );
  }
}

class JobRow extends StatelessWidget {
  const JobRow({super.key, required this.job, required this.name});

  final PrintJob job;
  final String name;

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    final j = job;
    final meta = [
      if (j.tags > 0)
        '${f.money(j.tags)} ${f.plural(j.tags, 'ценник', 'ценника', 'ценников')}',
      if (j.pages > 0)
        '${f.money(j.pages)} ${f.plural(j.pages, 'лист', 'листа', 'листов')}',
      f.hhmm(j.created),
    ].where((x) => x.isNotEmpty).join(' · ');
    return InkWell(
      onTap: () => context.push('/job/${j.id}'),
      child: SizedBox(
        height: 72,
        child: Padding(
          padding: const EdgeInsets.only(left: 16, right: 4),
          child: Row(
            children: [
              Expanded(
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Flexible(
                          child: Text(
                            name,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: t.textTheme.bodyLarge,
                          ),
                        ),
                        const SizedBox(width: 8),
                        jobBadge(j.status),
                      ],
                    ),
                    const SizedBox(height: 4),
                    Text(
                      meta,
                      style: t.textTheme.bodySmall!.copyWith(
                        color: t.colorScheme.onSurfaceVariant,
                        fontFeatures: tabular,
                      ),
                    ),
                  ],
                ),
              ),
              if (j.status == JobStatus.done)
                IconButton(
                  tooltip: 'Печать ещё раз',
                  icon: const Icon(Icons.print_rounded),
                  onPressed: () => context.push('/job/${j.id}?print=1'),
                ),
            ],
          ),
        ),
      ),
    );
  }
}
