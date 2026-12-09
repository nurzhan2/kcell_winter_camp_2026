import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';
import 'package:sensors_plus/sensors_plus.dart';

import '../../../app/theme.dart';
import '../../../app/widgets.dart';
import '../../../data/api.dart';
import '../../../data/models.dart';
import '../../../data/store.dart';
import '../../print/bloc/print_cubit.dart' show preferredTemplate;
import '../bloc/home_cubit.dart';
import 'hero.dart';

class HomePage extends StatelessWidget {
  const HomePage({super.key, this.tilt});

  final Stream<AccelerometerEvent>? tilt;

  @override
  Widget build(BuildContext context) => BlocProvider(
    create: (c) => HomeCubit(c.read<Api>(), c.read<Store>())..load(),
    child: HomeView(tilt: tilt),
  );
}

class HomeView extends StatelessWidget {
  const HomeView({super.key, this.tilt});

  final Stream<AccelerometerEvent>? tilt;

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    final s = context.watch<HomeCubit>().state;
    final h = MediaQuery.sizeOf(context).height;
    return Scaffold(
      body: RefreshIndicator(
        onRefresh: context.read<HomeCubit>().load,
        child: CustomScrollView(
          slivers: [
            SliverSafeArea(
              bottom: false,
              sliver: SliverToBoxAdapter(
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(20, 12, 20, 12),
                  child: Row(
                    children: [
                      const Expanded(
                        child: Text(
                          'Ценники',
                          style: TextStyle(
                            fontSize: 34,
                            fontWeight: FontWeight.w800,
                            height: 1.1,
                          ),
                        ),
                      ),
                      Semantics(
                        label: 'Профиль сотрудника',
                        child: const CircleAvatar(
                          radius: 18,
                          backgroundColor: Brand.lime,
                          child: Text(
                            'К',
                            style: TextStyle(
                              color: Brand.text,
                              fontWeight: FontWeight.w800,
                              fontSize: 16,
                            ),
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ),
            SliverToBoxAdapter(
              child: SizedBox(
                height: h * .55,
                child: HeroStage(
                  tilt: tilt,
                  slides: [
                    HeroSlide(
                      title: 'Печать ценников за минуту',
                      subtitle: 'Шаблоны, проверка качества, PDF на A4',
                      action: 'Напечатать',
                      onTap: () => context.go('/products'),
                    ),
                    HeroSlide(
                      title: 'Скан QR с полки',
                      subtitle: 'Цена, рассрочка и тариф за секунду',
                      action: 'Сканировать',
                      onTap: () => context.go('/scan'),
                    ),
                    HeroSlide(
                      title: 'Устаревшие цены',
                      subtitle: 'Перепечатайте только то, что изменилось',
                      action: 'Проверить',
                      onTap: () => context.go('/products?stale=1'),
                    ),
                  ],
                ),
              ),
            ),
            const SliverToBoxAdapter(child: _Header('Продолжить')),
            SliverToBoxAdapter(
              child: SizedBox(
                height: 168,
                child: s.loading
                    ? ListView.separated(
                        scrollDirection: Axis.horizontal,
                        padding: const EdgeInsets.symmetric(horizontal: 20),
                        itemCount: 3,
                        separatorBuilder: (_, _) => const SizedBox(width: 12),
                        itemBuilder: (_, _) =>
                            const Bone(width: 132, height: 168, radius: 22),
                      )
                    : s.recent.isEmpty
                    ? Padding(
                        padding: const EdgeInsets.symmetric(horizontal: 20),
                        child: Text(
                          'Шаблоны появятся, когда сервер будет на связи',
                          style: t.textTheme.bodyMedium!.copyWith(
                            color: t.colorScheme.onSurfaceVariant,
                          ),
                        ),
                      )
                    : ListView.separated(
                        scrollDirection: Axis.horizontal,
                        padding: const EdgeInsets.symmetric(horizontal: 20),
                        itemCount: s.recent.length,
                        separatorBuilder: (_, _) => const SizedBox(width: 12),
                        itemBuilder: (_, i) => Appear(
                          index: i,
                          axis: Axis.horizontal,
                          child: TemplateTile(template: s.recent[i]),
                        ),
                      ),
              ),
            ),
            SliverToBoxAdapter(
              child: Padding(
                padding: const EdgeInsets.fromLTRB(20, 20, 20, 24),
                child: _StaleRow(count: s.stale, loading: s.loading),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _Header extends StatelessWidget {
  const _Header(this.text);

  final String text;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.fromLTRB(20, 20, 20, 12),
    child: Text(text, style: Theme.of(context).textTheme.titleLarge),
  );
}

/// Карточка шаблона в ленте «Продолжить»: схема ценника, название, размер.
class TemplateTile extends StatelessWidget {
  const TemplateTile({super.key, required this.template});

  final TagTemplate template;

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    return Material(
      color: t.colorScheme.surface,
      borderRadius: BorderRadius.circular(22),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: () {
          HapticFeedback.selectionClick();
          preferredTemplate.value = template.slug;
          context.go('/products');
        },
        child: SizedBox(
          width: 132,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              SizedBox(
                height: 112,
                child: ColoredBox(
                  color: t.colorScheme.surfaceContainer,
                  child: Center(
                    child: AspectRatio(
                      aspectRatio: template.width > 0 && template.height > 0
                          ? (template.width / template.height).clamp(.6, 1.6)
                          : 1.27,
                      child: Padding(
                        padding: const EdgeInsets.all(16),
                        child: CustomPaint(
                          painter: _MiniTag(compact: template.width < 40),
                        ),
                      ),
                    ),
                  ),
                ),
              ),
              Padding(
                padding: const EdgeInsets.fromLTRB(12, 8, 8, 0),
                child: Text(
                  template.name,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: t.textTheme.bodyMedium,
                ),
              ),
              Padding(
                padding: const EdgeInsets.symmetric(horizontal: 12),
                child: Text(
                  template.size,
                  style: t.textTheme.bodySmall!.copyWith(
                    color: t.colorScheme.onSurfaceVariant,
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

/// Схема ценника: белый лист, фиолетовая плашка, строки, квадрат QR.
class _MiniTag extends CustomPainter {
  _MiniTag({required this.compact});

  final bool compact;

  @override
  void paint(Canvas canvas, Size s) {
    final r = RRect.fromRectAndRadius(
      Offset.zero & s,
      const Radius.circular(4),
    );
    canvas.drawRRect(r, Paint()..color = Colors.white);
    final line = Paint()..color = const Color(0xFFCFC8D6);
    canvas.drawRect(
      Rect.fromLTWH(
        s.width * .12,
        s.height * .1,
        s.width * .76,
        s.height * .07,
      ),
      line,
    );
    if (compact) {
      canvas.drawRect(
        Rect.fromLTWH(s.width * .25, s.height * .3, s.width * .5, s.width * .5),
        Paint()..color = Brand.deep,
      );
      return;
    }
    canvas.drawRRect(
      RRect.fromRectAndRadius(
        Rect.fromLTWH(
          s.width * .08,
          s.height * .26,
          s.width * .52,
          s.height * .18,
        ),
        const Radius.circular(2),
      ),
      Paint()..color = Brand.purple,
    );
    canvas.drawRect(
      Rect.fromLTWH(
        s.width * .08,
        s.height * .56,
        s.width * .4,
        s.height * .06,
      ),
      line,
    );
    canvas.drawRect(
      Rect.fromLTWH(s.width * .08, s.height * .7, s.width * .3, s.height * .06),
      line,
    );
    canvas.drawRect(
      Rect.fromLTWH(s.width * .66, s.height * .3, s.width * .26, s.width * .26),
      Paint()..color = Brand.deep,
    );
  }

  @override
  bool shouldRepaint(_MiniTag old) => old.compact != compact;
}

class _StaleRow extends StatelessWidget {
  const _StaleRow({required this.count, required this.loading});

  final int? count;
  final bool loading;

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    final n = count ?? 0;
    return Material(
      color: t.colorScheme.surface,
      borderRadius: BorderRadius.circular(16),
      child: InkWell(
        borderRadius: BorderRadius.circular(16),
        onTap: () => context.go('/products?stale=1'),
        child: ConstrainedBox(
          constraints: const BoxConstraints(minHeight: 72),
          child: Padding(
            padding: const EdgeInsets.only(
              left: 16,
              right: 8,
              top: 12,
              bottom: 12,
            ),
            child: Row(
              children: [
                Icon(
                  Icons.history_rounded,
                  color: n > 0 ? Brand.crimson : t.colorScheme.onSurfaceVariant,
                ),
                const SizedBox(width: 16),
                Expanded(
                  child: Column(
                    mainAxisAlignment: MainAxisAlignment.center,
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Устаревшие ценники',
                        style: t.textTheme.titleMedium,
                      ),
                      Text(
                        loading
                            ? 'Проверяем цены…'
                            : count == null
                            ? 'Нет связи с сервером'
                            : n == 0
                            ? 'Все цены на полке актуальны'
                            : 'Цена изменилась после печати',
                        style: t.textTheme.bodySmall!.copyWith(
                          color: t.colorScheme.onSurfaceVariant,
                        ),
                      ),
                    ],
                  ),
                ),
                if (n > 0)
                  StatusBadge('$n', color: Brand.crimson, onColor: Colors.white)
                else if (count == 0)
                  const StatusBadge('0', color: Brand.lime),
                const Icon(Icons.chevron_right_rounded),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
