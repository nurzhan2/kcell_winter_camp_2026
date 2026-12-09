import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';

import '../../../app/router.dart';
import '../../../app/theme.dart';
import '../../../app/widgets.dart';
import '../../../data/api.dart';
import '../../../data/format.dart' as f;
import '../../../data/models.dart';
import '../bloc/products_cubit.dart';
import '../bloc/selection_cubit.dart';

class ProductsPage extends StatelessWidget {
  const ProductsPage({super.key, this.staleOnly = false});

  /// Открыть сразу с фильтром «Только устаревшие» (ссылка с главной).
  final bool staleOnly;

  @override
  Widget build(BuildContext context) => BlocProvider(
    create: (c) => ProductsCubit(c.read<Api>())..load(staleOnly: staleOnly),
    child: ProductsView(staleOnly: staleOnly),
  );
}

class ProductsView extends StatefulWidget {
  const ProductsView({super.key, this.staleOnly = false});

  final bool staleOnly;

  @override
  State<ProductsView> createState() => _ProductsViewState();
}

class _ProductsViewState extends State<ProductsView> {
  final _q = TextEditingController();
  Timer? _debounce;

  @override
  void initState() {
    super.initState();
    tab.addListener(_onTab);
  }

  // вкладка живёт в IndexedStack: переход с главной меняет только параметр
  @override
  void didUpdateWidget(ProductsView old) {
    super.didUpdateWidget(old);
    final c = context.read<ProductsCubit>();
    if (widget.staleOnly != old.staleOnly &&
        widget.staleOnly != c.state.staleOnly) {
      c.load(staleOnly: widget.staleOnly);
    }
  }

  // после смены сервера в настройках список мог остаться в ошибке
  void _onTab() {
    final c = context.read<ProductsCubit>();
    if (tab.value == Tabs.products && c.state.load == Load.error) c.load();
  }

  @override
  void dispose() {
    tab.removeListener(_onTab);
    _debounce?.cancel();
    _q.dispose();
    super.dispose();
  }

  void _search(String v) {
    _debounce?.cancel();
    _debounce = Timer(
      const Duration(milliseconds: 300),
      () => context.read<ProductsCubit>().load(query: v.trim()),
    );
  }

  @override
  Widget build(BuildContext context) {
    final s = context.watch<ProductsCubit>().state;
    final sel = context.watch<SelectionCubit>();
    return Scaffold(
      appBar: AppBar(
        title: const Text('Товары'),
        bottom: PreferredSize(
          preferredSize: const Size.fromHeight(112),
          child: Padding(
            padding: const EdgeInsets.fromLTRB(16, 0, 16, 8),
            child: Column(
              children: [
                TextField(
                  controller: _q,
                  onChanged: _search,
                  textInputAction: TextInputAction.search,
                  decoration: InputDecoration(
                    hintText: 'Название или модель',
                    prefixIcon: const Icon(Icons.search_rounded),
                    isDense: true,
                    suffixIcon: _q.text.isEmpty
                        ? null
                        : IconButton(
                            tooltip: 'Очистить',
                            icon: const Icon(Icons.close_rounded),
                            onPressed: () {
                              _q.clear();
                              _search('');
                              setState(() {});
                            },
                          ),
                  ),
                ),
                const SizedBox(height: 8),
                SizedBox(
                  height: 40,
                  child: Row(
                    children: [
                      FilterChip(
                        label: const Text('Только устаревшие'),
                        avatar: s.staleOnly
                            ? null
                            : const Icon(Icons.history_rounded, size: 18),
                        selected: s.staleOnly,
                        onSelected: (_) =>
                            context.read<ProductsCubit>().toggleStale(),
                      ),
                      const Spacer(),
                      if (s.staleOnly && s.items.isNotEmpty)
                        TextButton(
                          onPressed: () {
                            for (final p in s.items) {
                              if (!sel.has(p.id)) {
                                sel.add(p, p.stale?.copies ?? 1);
                              }
                            }
                          },
                          child: Text('Выбрать все ${s.items.length}'),
                        ),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
      body: RefreshIndicator(
        onRefresh: () => context.read<ProductsCubit>().load(),
        child: switch (s.load) {
          Load.loading => ListView.separated(
            physics: const NeverScrollableScrollPhysics(),
            itemCount: 8,
            separatorBuilder: (_, _) => const Divider(indent: 16),
            itemBuilder: (_, i) => BoneRow(wide: i.isEven),
          ),
          Load.error => ListView(
            children: [
              MessageView.error(
                s.error!.message,
                offline: s.error!.offline,
                onRetry: () => context.read<ProductsCubit>().load(),
              ),
            ],
          ),
          Load.ready when s.items.isEmpty && s.staleOnly => ListView(
            children: const [
              MessageView(
                icon: Icons.check_circle_outline_rounded,
                title: 'Все ценники актуальны',
                text: 'Перепечатывать нечего',
              ),
            ],
          ),
          Load.ready when s.items.isEmpty => ListView(
            children: [
              MessageView(
                icon: Icons.search_off_rounded,
                title: s.query.isEmpty ? 'Товаров пока нет' : 'Ничего не нашли',
                text: s.query.isEmpty
                    ? 'Загрузите каталог на сервере'
                    : 'Проверьте запрос «${s.query}»',
              ),
            ],
          ),
          Load.ready => ListView.separated(
            padding: const EdgeInsets.only(bottom: 16),
            itemCount: s.items.length,
            separatorBuilder: (_, _) => const Divider(indent: 64),
            itemBuilder: (_, i) => Appear(
              index: i,
              child: ProductRow(
                product: s.items[i],
                copies: sel.copiesOf(s.items[i].id),
              ),
            ),
          ),
        },
      ),
      bottomNavigationBar: sel.state.isEmpty ? null : const SelectionBar(),
    );
  }
}

class ProductRow extends StatelessWidget {
  const ProductRow({super.key, required this.product, required this.copies});

  final Product product;
  final int copies;

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    final sel = context.read<SelectionCubit>();
    final on = copies > 0;
    return InkWell(
      onTap: () {
        HapticFeedback.selectionClick();
        sel.toggle(product);
      },
      child: Container(
        constraints: const BoxConstraints(minHeight: 72),
        color: on ? t.colorScheme.primary.withValues(alpha: .06) : null,
        padding: const EdgeInsets.only(left: 4, right: 8),
        child: Row(
          children: [
            Checkbox(value: on, onChanged: (_) => sel.toggle(product)),
            const SizedBox(width: 4),
            Expanded(
              child: Padding(
                padding: const EdgeInsets.symmetric(vertical: 10),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      product.name,
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      style: t.textTheme.bodyLarge,
                    ),
                    const SizedBox(height: 4),
                    Wrap(
                      spacing: 8,
                      runSpacing: 4,
                      crossAxisAlignment: WrapCrossAlignment.center,
                      children: [
                        Text(
                          f.price(product.price, product.currency),
                          style: t.textTheme.bodyMedium!.copyWith(
                            fontWeight: FontWeight.w700,
                            fontFeatures: tabular,
                          ),
                        ),
                        if (product.hasInstallment)
                          InstallmentChip(
                            monthly: product.monthly,
                            months: product.months,
                          ),
                        if (product.stale != null)
                          const StatusBadge(
                            'Устарел',
                            color: Brand.crimson,
                            onColor: Colors.white,
                          ),
                      ],
                    ),
                  ],
                ),
              ),
            ),
            if (on)
              CopiesStepper(
                value: copies,
                onChanged: (n) => sel.setCopies(product.id, n),
              ),
          ],
        ),
      ),
    );
  }
}

/// Копии: − n +
class CopiesStepper extends StatelessWidget {
  const CopiesStepper({
    super.key,
    required this.value,
    required this.onChanged,
  });

  final int value;
  final ValueChanged<int> onChanged;

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        IconButton(
          tooltip: 'Меньше',
          visualDensity: VisualDensity.compact,
          icon: Icon(
            value == 1 ? Icons.delete_outline_rounded : Icons.remove_rounded,
          ),
          onPressed: () => onChanged(value - 1),
        ),
        SizedBox(
          width: 28,
          child: Text(
            '$value',
            key: const ValueKey('copies'),
            textAlign: TextAlign.center,
            style: t.textTheme.titleMedium!.copyWith(
              fontWeight: FontWeight.w700,
              fontFeatures: tabular,
            ),
          ),
        ),
        IconButton(
          tooltip: 'Больше',
          visualDensity: VisualDensity.compact,
          icon: const Icon(Icons.add_rounded),
          onPressed: value >= SelectionCubit.maxCopies
              ? null
              : () => onChanged(value + 1),
        ),
      ],
    );
  }
}

class SelectionBar extends StatelessWidget {
  const SelectionBar({super.key});

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    final sel = context.watch<SelectionCubit>();
    final n = sel.state.length, total = sel.total;
    return Material(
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
                    Text('Выбрано $n', style: t.textTheme.titleMedium),
                    Text(
                      '$total ${f.plural(total, 'ценник', 'ценника', 'ценников')}',
                      style: t.textTheme.bodySmall!.copyWith(
                        color: t.colorScheme.onSurfaceVariant,
                      ),
                    ),
                  ],
                ),
              ),
              TextButton(onPressed: sel.clear, child: const Text('Сбросить')),
              const SizedBox(width: 8),
              FilledButton.icon(
                onPressed: () => context.push('/print'),
                icon: const Icon(Icons.print_rounded),
                label: const Text('Печать'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
