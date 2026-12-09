import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';

import '../features/home/view/home_page.dart';
import '../features/jobs/view/job_page.dart';
import '../features/jobs/view/jobs_page.dart';
import '../features/print/view/print_page.dart';
import '../features/products/bloc/selection_cubit.dart';
import '../features/products/view/products_page.dart';
import '../features/scanner/view/scanner_page.dart';
import '../features/settings/view/settings_page.dart';
import 'theme.dart';

/// Индексы вкладок.
abstract final class Tabs {
  static const home = 0, scan = 1, products = 2, jobs = 3, settings = 4;
}

/// Текущая вкладка: сканер выключает камеру, когда не виден.
final tab = ValueNotifier(Tabs.home);

GoRouter buildRouter() => GoRouter(
  initialLocation: '/home',
  routes: [
    StatefulShellRoute.indexedStack(
      builder: (context, state, shell) => HomeShell(shell: shell),
      branches: [
        _branch('/home', (_, _) => const HomePage()),
        _branch('/scan', (_, _) => const ScannerPage()),
        _branch(
          '/products',
          (_, s) =>
              ProductsPage(staleOnly: s.uri.queryParameters['stale'] == '1'),
        ),
        _branch('/jobs', (_, _) => const JobsPage()),
        _branch('/settings', (_, _) => const SettingsPage()),
      ],
    ),
    GoRoute(path: '/print', builder: (_, _) => const PrintPage()),
    GoRoute(
      path: '/job/:id',
      builder: (_, s) => JobPage(
        id: s.pathParameters['id']!,
        printNow: s.uri.queryParameters['print'] == '1',
      ),
    ),
  ],
);

StatefulShellBranch _branch(String path, GoRouterWidgetBuilder b) =>
    StatefulShellBranch(
      routes: [GoRoute(path: path, builder: b)],
    );

class HomeShell extends StatelessWidget {
  const HomeShell({super.key, required this.shell});

  final StatefulNavigationShell shell;

  @override
  Widget build(BuildContext context) {
    tab.value = shell.currentIndex;
    final n = context.select((SelectionCubit c) => c.state.length);
    return Scaffold(
      body: shell,
      bottomNavigationBar: FloatingNav(
        index: shell.currentIndex,
        onTap: (i) {
          HapticFeedback.selectionClick();
          shell.goBranch(i, initialLocation: i == shell.currentIndex);
        },
        items: [
          const NavItem(Icons.home_outlined, Icons.home_rounded, 'Главная'),
          const NavItem(
            Icons.qr_code_scanner_rounded,
            Icons.qr_code_scanner_rounded,
            'Сканер',
          ),
          NavItem(Icons.sell_outlined, Icons.sell_rounded, 'Товары', badge: n),
          const NavItem(
            Icons.receipt_long_outlined,
            Icons.receipt_long_rounded,
            'Задания',
          ),
          const NavItem(
            Icons.settings_outlined,
            Icons.settings_rounded,
            'Настройки',
          ),
        ],
      ),
    );
  }
}

class NavItem {
  const NavItem(this.icon, this.active, this.label, {this.badge = 0});

  final IconData icon, active;
  final String label;
  final int badge;
}

/// Плавающая капсула навигации (HERO.md): радиус 32, отступ 12 от краёв,
/// активный пункт на подложке-пилюле.
class FloatingNav extends StatelessWidget {
  const FloatingNav({
    super.key,
    required this.index,
    required this.items,
    required this.onTap,
  });

  final int index;
  final List<NavItem> items;
  final ValueChanged<int> onTap;

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    final fast = MediaQuery.disableAnimationsOf(context);
    return SafeArea(
      top: false,
      child: Container(
        margin: const EdgeInsets.fromLTRB(12, 4, 12, 12),
        height: 64,
        padding: const EdgeInsets.symmetric(horizontal: 6),
        decoration: BoxDecoration(
          color: context.kc.nav,
          borderRadius: BorderRadius.circular(32),
          border: Border.all(color: t.colorScheme.outlineVariant),
        ),
        child: Row(
          children: [
            for (final (i, it) in items.indexed)
              Expanded(
                child: Semantics(
                  selected: i == index,
                  button: true,
                  label: it.label,
                  child: InkResponse(
                    onTap: () => onTap(i),
                    radius: 32,
                    child: ExcludeSemantics(
                      child: Column(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          AnimatedContainer(
                            duration: fast
                                ? Duration.zero
                                : const Duration(milliseconds: 220),
                            curve: Curves.easeOutCubic,
                            width: i == index ? 52 : 36,
                            height: 30,
                            decoration: BoxDecoration(
                              color: i == index
                                  ? t.colorScheme.primary.withValues(alpha: .28)
                                  : null,
                              borderRadius: BorderRadius.circular(15),
                            ),
                            child: Badge(
                              isLabelVisible: it.badge > 0,
                              label: Text('${it.badge}'),
                              child: Icon(
                                i == index ? it.active : it.icon,
                                size: 22,
                                color: i == index
                                    ? t.colorScheme.onSurface
                                    : t.colorScheme.onSurfaceVariant,
                              ),
                            ),
                          ),
                          const SizedBox(height: 2),
                          Text(
                            it.label,
                            maxLines: 1,
                            overflow: TextOverflow.fade,
                            softWrap: false,
                            style: TextStyle(
                              fontSize: 11,
                              fontWeight: i == index
                                  ? FontWeight.w700
                                  : FontWeight.w500,
                              color: i == index
                                  ? t.colorScheme.onSurface
                                  : t.colorScheme.onSurfaceVariant,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
              ),
          ],
        ),
      ),
    );
  }
}
