import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';

import '../../../app/theme.dart';
import '../../../app/widgets.dart';
import '../../../data/api.dart';
import '../../../data/format.dart' as f;
import '../../../data/models.dart';
import '../../../data/store.dart';
import '../../products/bloc/products_cubit.dart' show Load;
import '../../products/bloc/selection_cubit.dart';
import '../../products/view/products_page.dart' show CopiesStepper;
import '../bloc/print_cubit.dart';
import 'tag_preview.dart';

class PrintPage extends StatelessWidget {
  const PrintPage({super.key, this.preview = true});

  /// В тестах WebView недоступен.
  final bool preview;

  @override
  Widget build(BuildContext context) => BlocProvider(
    create: (c) => PrintCubit(c.read<Api>(), c.read<Store>())..load(),
    child: PrintView(preview: preview),
  );
}

class PrintView extends StatelessWidget {
  const PrintView({super.key, this.preview = true});

  final bool preview;

  Future<void> _submit(BuildContext context) async {
    HapticFeedback.mediumImpact();
    final sel = context.read<SelectionCubit>();
    final items = {for (final l in sel.state) l.product.id: l.copies};
    final cubit = context.read<PrintCubit>();
    final id = await cubit.submit(items);
    if (!context.mounted) return;
    if (id == null) {
      snack(
        context,
        cubit.state.error?.message ?? 'Не удалось создать задание',
      );
      return;
    }
    sel.clear();
    context.pushReplacement('/job/$id');
  }

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    final s = context.watch<PrintCubit>().state;
    final sel = context.watch<SelectionCubit>();
    final lines = sel.state;
    final tpl = s.template;
    final total = sel.total;
    final per = tpl == null ? 0 : perPage(tpl, s.page);
    final sheets = per == 0 ? 0 : (total / per).ceil();

    if (lines.isEmpty) {
      return Scaffold(
        appBar: AppBar(title: const Text('Печать')),
        body: MessageView(
          icon: Icons.sell_outlined,
          title: 'Пачка пуста',
          text: 'Отсканируйте ценник или выберите товары в списке',
          action: 'К товарам',
          onAction: () => context.go('/products'),
        ),
      );
    }

    return Scaffold(
      appBar: AppBar(title: const Text('Печать')),
      body: ListView(
        padding: const EdgeInsets.only(bottom: 24),
        children: [
          const _Header('Шаблон'),
          SizedBox(
            height: 196,
            child: switch (s.load) {
              Load.loading => ListView.separated(
                scrollDirection: Axis.horizontal,
                padding: const EdgeInsets.symmetric(horizontal: 16),
                itemCount: 3,
                separatorBuilder: (_, _) => const SizedBox(width: 12),
                itemBuilder: (_, _) =>
                    const Bone(width: 168, height: 196, radius: 12),
              ),
              Load.error => MessageView.error(
                s.error!.message,
                offline: s.error!.offline,
                onRetry: context.read<PrintCubit>().load,
              ),
              Load.ready => ListView.separated(
                scrollDirection: Axis.horizontal,
                padding: const EdgeInsets.symmetric(horizontal: 16),
                itemCount: s.templates.length,
                separatorBuilder: (_, _) => const SizedBox(width: 12),
                itemBuilder: (_, i) => _TemplateCard(
                  template: s.templates[i],
                  product: lines.first.product.id,
                  selected: s.templates[i].slug == s.slug,
                  preview: preview,
                ),
              ),
            },
          ),
          _Header('Товары · ${lines.length}'),
          Card(
            margin: const EdgeInsets.symmetric(horizontal: 16),
            child: Column(
              children: [
                for (final (i, l) in lines.indexed) ...[
                  if (i > 0) const Divider(indent: 16),
                  _LineRow(line: l),
                ],
              ],
            ),
          ),
          const _Header('Лист'),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16),
            child: SegmentedButton<String>(
              showSelectedIcon: false,
              segments: [
                for (final p in pages.keys)
                  ButtonSegment(value: p, label: Text(p)),
              ],
              selected: {s.page},
              onSelectionChanged: (v) =>
                  context.read<PrintCubit>().setPage(v.first),
            ),
          ),
          SwitchListTile(
            value: s.cutMarks,
            onChanged: context.read<PrintCubit>().setCutMarks,
            title: const Text('Метки реза'),
            contentPadding: const EdgeInsets.symmetric(horizontal: 16),
          ),
          if (tpl != null && per == 0)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16),
              child: Text(
                'Ценник ${tpl.size} не влезает на ${s.page}',
                style: t.textTheme.bodyMedium!.copyWith(
                  color: t.colorScheme.error,
                ),
              ),
            ),
        ],
      ),
      bottomNavigationBar: Material(
        color: t.colorScheme.surface,
        child: SafeArea(
          top: false,
          child: Container(
            decoration: BoxDecoration(
              border: Border(
                top: BorderSide(color: t.colorScheme.outlineVariant),
              ),
            ),
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 12),
            child: Row(
              children: [
                Expanded(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        '$total ${f.plural(total, 'ценник', 'ценника', 'ценников')}',
                        style: t.textTheme.titleMedium!.copyWith(
                          fontWeight: FontWeight.w700,
                          fontFeatures: tabular,
                        ),
                      ),
                      if (sheets > 0)
                        Text(
                          '${s.page} · $sheets ${f.plural(sheets, 'лист', 'листа', 'листов')} · по $per на листе',
                          style: t.textTheme.bodySmall!.copyWith(
                            color: t.colorScheme.onSurfaceVariant,
                          ),
                        ),
                    ],
                  ),
                ),
                FilledButton.icon(
                  onPressed: s.sending || tpl == null || per == 0
                      ? null
                      : () => _submit(context),
                  icon: s.sending
                      ? const SizedBox.square(
                          dimension: 18,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : const Icon(Icons.picture_as_pdf_rounded),
                  label: const Text('Сформировать PDF'),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _Header extends StatelessWidget {
  const _Header(this.text);

  final String text;

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 20, 16, 8),
      child: Text(
        text,
        style: t.textTheme.labelLarge!.copyWith(
          color: t.colorScheme.onSurfaceVariant,
        ),
      ),
    );
  }
}

class _TemplateCard extends StatelessWidget {
  const _TemplateCard({
    required this.template,
    required this.product,
    required this.selected,
    required this.preview,
  });

  final TagTemplate template;
  final String product;
  final bool selected;
  final bool preview;

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    const size = Size(166, 116);
    return Semantics(
      selected: selected,
      button: true,
      label: template.name,
      child: GestureDetector(
        onTap: () {
          HapticFeedback.selectionClick();
          context.read<PrintCubit>().pick(template.slug);
        },
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 150),
          width: 168,
          decoration: BoxDecoration(
            color: t.colorScheme.surface,
            borderRadius: BorderRadius.circular(12),
            border: Border.all(
              color: selected
                  ? t.colorScheme.primary
                  : t.colorScheme.outlineVariant,
              width: selected ? 2 : 1,
            ),
          ),
          clipBehavior: Clip.antiAlias,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              preview
                  ? TagPreview(template: template, product: product, size: size)
                  : const SizedBox.square(dimension: 116),
              const Divider(),
              Expanded(
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(10, 6, 8, 6),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        template.name,
                        maxLines: 2,
                        overflow: TextOverflow.ellipsis,
                        style: t.textTheme.bodySmall!.copyWith(
                          fontWeight: selected
                              ? FontWeight.w700
                              : FontWeight.w500,
                        ),
                      ),
                      const Spacer(),
                      Row(
                        children: [
                          Text(
                            template.size,
                            style: t.textTheme.bodySmall!.copyWith(
                              color: t.colorScheme.onSurfaceVariant,
                            ),
                          ),
                          const Spacer(),
                          if (selected)
                            Icon(
                              Icons.check_circle_rounded,
                              size: 18,
                              color: t.colorScheme.primary,
                            ),
                        ],
                      ),
                    ],
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _LineRow extends StatelessWidget {
  const _LineRow({required this.line});

  final Line line;

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    final p = line.product;
    return Padding(
      padding: const EdgeInsets.only(left: 16, right: 4),
      child: SizedBox(
        height: 64,
        child: Row(
          children: [
            Expanded(
              child: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    p.name,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: t.textTheme.bodyMedium,
                  ),
                  Text(
                    f.price(p.price, p.currency),
                    style: t.textTheme.bodySmall!.copyWith(
                      fontWeight: FontWeight.w700,
                      fontFeatures: tabular,
                      color: t.colorScheme.onSurfaceVariant,
                    ),
                  ),
                ],
              ),
            ),
            CopiesStepper(
              value: line.copies,
              onChanged: (n) =>
                  context.read<SelectionCubit>().setCopies(p.id, n),
            ),
          ],
        ),
      ),
    );
  }
}
