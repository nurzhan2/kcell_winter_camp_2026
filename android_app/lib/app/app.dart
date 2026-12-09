import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';

import '../data/api.dart';
import '../data/store.dart';
import '../features/products/bloc/selection_cubit.dart';
import 'router.dart';
import 'theme.dart';

class App extends StatefulWidget {
  const App({super.key, required this.api, required this.store, this.router});

  final Api api;
  final Store store;
  final GoRouter? router;

  @override
  State<App> createState() => _AppState();
}

class _AppState extends State<App> {
  late final router = widget.router ?? buildRouter();

  @override
  Widget build(BuildContext context) {
    return MultiRepositoryProvider(
      providers: [
        RepositoryProvider.value(value: widget.api),
        RepositoryProvider.value(value: widget.store),
      ],
      child: BlocProvider(
        create: (_) => SelectionCubit(),
        child: MaterialApp.router(
          title: 'Kcell Ценники',
          debugShowCheckedModeBanner: false,
          theme: buildTheme(Brightness.light),
          darkTheme: buildTheme(Brightness.dark),
          themeMode: ThemeMode.dark, // HERO.md: всё приложение в тёмной теме
          routerConfig: router,
        ),
      ),
    );
  }
}
