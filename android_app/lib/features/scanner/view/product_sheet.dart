import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../../app/theme.dart';
import '../../../app/widgets.dart';
import '../../../data/format.dart' as f;
import '../../../data/models.dart';

enum SheetAction { print, more }

/// Карточка отсканированного товара: цены и рассрочка как на ценнике.
class ProductSheet extends StatelessWidget {
  const ProductSheet({super.key, required this.product, this.inBatch = 0});

  final Product product;
  final int inBatch;

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    final muted = t.textTheme.bodySmall!.copyWith(
      color: t.colorScheme.onSurfaceVariant,
    );
    final p = product;
    return SafeArea(
      child: SingleChildScrollView(
        padding: EdgeInsets.zero,
        child: Padding(
          padding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                p.name,
                style: t.textTheme.titleMedium!.copyWith(
                  fontWeight: FontWeight.w600,
                ),
              ),
              const SizedBox(height: 4),
              Text(p.id, style: muted),
              const SizedBox(height: 16),
              if (p.stale case final st?) ...[
                StalePlate(stale: st, currency: p.currency),
                const SizedBox(height: 16),
              ],
              if (p.hasInstallment) ...[
                InstallmentChip(
                  monthly: p.monthly,
                  months: p.months,
                  big: true,
                ),
                const SizedBox(height: 16),
              ],
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(
                    child: _Price(
                      label: 'Тарифпен / С тарифом',
                      value: p.price,
                      cur: p.currency,
                      main: true,
                    ),
                  ),
                  Expanded(
                    child: _Price(
                      label: 'Тарифсіз / Без тарифа',
                      value: p.priceBase,
                      cur: p.currency,
                    ),
                  ),
                ],
              ),
              if (p.minutes > 0 || p.gb > 0) ...[
                const SizedBox(height: 12),
                Text(
                  'Тариф: ${p.minutes} мин на другие сети · ${p.gb} ГБ',
                  style: muted,
                ),
              ],
              const SizedBox(height: 20),
              Row(
                children: [
                  Expanded(
                    child: OutlinedButton(
                      onPressed: () => Navigator.pop(context, SheetAction.more),
                      child: const Text('Сканировать ещё'),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: p.stale != null
                        ? FilledButton.icon(
                            onPressed: () {
                              HapticFeedback.heavyImpact();
                              Navigator.pop(context, SheetAction.print);
                            },
                            icon: const Icon(Icons.autorenew_rounded),
                            label: const Text('Перепечатать'),
                          )
                        : FilledButton.icon(
                            onPressed: () =>
                                Navigator.pop(context, SheetAction.print),
                            icon: const Icon(Icons.print_rounded),
                            label: Text(
                              inBatch > 0
                                  ? 'В печать · ${inBatch + 1}'
                                  : 'В печать',
                            ),
                          ),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _Price extends StatelessWidget {
  const _Price({
    required this.label,
    required this.value,
    required this.cur,
    this.main = false,
  });

  final String label;
  final num value;
  final String cur;
  final bool main;

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          label,
          style: t.textTheme.bodySmall!.copyWith(
            color: t.colorScheme.onSurfaceVariant,
          ),
        ),
        const SizedBox(height: 2),
        Text(
          f.price(value, cur),
          style: (main ? t.textTheme.titleLarge : t.textTheme.titleMedium)!
              .copyWith(
                fontWeight: FontWeight.w700,
                fontFeatures: tabular,
                color: main ? null : t.colorScheme.onSurfaceVariant,
              ),
        ),
      ],
    );
  }
}

/// Красная плашка: на полке висит ценник со старой ценой.
class StalePlate extends StatelessWidget {
  const StalePlate({super.key, required this.stale, this.currency = 'KZT'});

  final Stale stale;
  final String currency;

  @override
  Widget build(BuildContext context) {
    const white = TextStyle(color: Colors.white, fontFeatures: tabular);
    return Semantics(
      liveRegion: true,
      child: Container(
        width: double.infinity,
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(
          color: Brand.crimson,
          borderRadius: BorderRadius.circular(8),
        ),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Icon(Icons.error_rounded, color: Colors.white),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Цена изменилась',
                    style: white.copyWith(
                      fontSize: 16,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  const SizedBox(height: 2),
                  Text(
                    staleText(stale, currency),
                    style: white.copyWith(
                      fontSize: 14,
                      fontWeight: FontWeight.w500,
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Что именно поменялось: цена с тарифом важнее всего, потом рассрочка.
String staleText(Stale s, [String currency = 'KZT']) {
  final (o, n) = (s.old, s.now);
  if (o.price != n.price) {
    return 'было ${f.price(o.price, currency)}, стало ${f.price(n.price, currency)}';
  }
  if (o.monthly != n.monthly || o.months != n.months) {
    return 'рассрочка: было ${f.installment(o.monthly, o.months)}, '
        'стало ${f.installment(n.monthly, n.months)}';
  }
  return 'без тарифа: было ${f.price(o.base, currency)}, стало ${f.price(n.base, currency)}';
}
