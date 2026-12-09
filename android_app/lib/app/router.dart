import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';

import '../features/jobs/view/job_page.dart';
import '../features/jobs/view/jobs_page.dart';
import '../features/print/view/print_page.dart';
import '../features/products/bloc/selection_cubit.dart';
import '../features/products/view/products_page.dart';
import '../features/scanner/view/scanner_page.dart';
import '../features/settings/view/settings_page.dart';

/// Текущая вкладка: сканер выключает камеру, когда не виден.
final tab = ValueNotifier(0);

GoRouter buildRouter() => GoRouter(
      initialLocation: '/scan',
      routes: [
        StatefulShellRoute.indexedStack(
          builder: (context, state, shell) => HomeShell(shell: shell),
          branches: [
            _branch('/scan', (_) => const ScannerPage()),
            _branch('/products', (_) => const ProductsPage()),
            _branch('/jobs', (_) => const JobsPage()),
            _branch('/settings', (_) => const SettingsPage()),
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

StatefulShellBranch _branch(String path, WidgetBuilder b) =>
    StatefulShellBranch(routes: [
      GoRoute(path: path, builder: (c, _) => b(c)),
    ]);

class HomeShell extends StatelessWidget {
  const HomeShell({super.key, required this.shell});

  final StatefulNavigationShell shell;

  @override
  Widget build(BuildContext context) {
    tab.value = shell.currentIndex;
    final n = context.select((SelectionCubit c) => c.state.length);
    return Scaffold(
      body: shell,
      bottomNavigationBar: NavigationBar(
        selectedIndex: shell.currentIndex,
        onDestinationSelected: (i) =>
            shell.goBranch(i, initialLocation: i == shell.currentIndex),
        destinations: [
          const NavigationDestination(
            icon: Icon(Icons.qr_code_scanner_rounded),
            label: 'Сканер',
          ),
          NavigationDestination(
            icon: Badge(
              isLabelVisible: n > 0,
              label: Text('$n'),
              child: const Icon(Icons.sell_outlined),
            ),
            selectedIcon: Badge(
              isLabelVisible: n > 0,
              label: Text('$n'),
              child: const Icon(Icons.sell_rounded),
            ),
            label: 'Товары',
          ),
          const NavigationDestination(
            icon: Icon(Icons.receipt_long_outlined),
            selectedIcon: Icon(Icons.receipt_long_rounded),
            label: 'Задания',
          ),
          const NavigationDestination(
            icon: Icon(Icons.settings_outlined),
            selectedIcon: Icon(Icons.settings_rounded),
            label: 'Настройки',
          ),
        ],
      ),
    );
  }
}
