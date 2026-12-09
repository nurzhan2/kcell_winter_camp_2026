import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

import '../../../app/theme.dart';
import '../../../app/widgets.dart';
import '../../../data/api.dart';
import '../../../data/store.dart';
import '../bloc/settings_cubit.dart';

class SettingsPage extends StatelessWidget {
  const SettingsPage({super.key});

  @override
  Widget build(BuildContext context) => BlocProvider(
    create: (c) => SettingsCubit(c.read<Api>(), c.read<Store>())..check(),
    child: const SettingsView(),
  );
}

class SettingsView extends StatefulWidget {
  const SettingsView({super.key});

  @override
  State<SettingsView> createState() => _SettingsViewState();
}

class _SettingsViewState extends State<SettingsView> {
  late final _url = TextEditingController(
    text: context.read<SettingsCubit>().state.base,
  );

  @override
  void dispose() {
    _url.dispose();
    super.dispose();
  }

  void _save([String? v]) {
    if (v != null) _url.text = v;
    FocusScope.of(context).unfocus();
    context.read<SettingsCubit>().save(_url.text);
  }

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    final s = context.watch<SettingsCubit>().state;
    final muted = t.textTheme.bodySmall!.copyWith(
      color: t.colorScheme.onSurfaceVariant,
    );
    return Scaffold(
      appBar: AppBar(title: const Text('Настройки')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Text(
            'Адрес сервера',
            style: t.textTheme.labelLarge!.copyWith(
              color: t.colorScheme.onSurfaceVariant,
            ),
          ),
          const SizedBox(height: 8),
          TextField(
            controller: _url,
            keyboardType: TextInputType.url,
            textInputAction: TextInputAction.done,
            onSubmitted: (_) => _save(),
            decoration: const InputDecoration(
              prefixIcon: Icon(Icons.dns_rounded),
            ),
          ),
          const SizedBox(height: 8),
          Wrap(
            spacing: 8,
            children: [
              ActionChip(
                label: const Text('Railway'),
                onPressed: () => _save(Store.railway),
              ),
              ActionChip(
                label: const Text('Эмулятор · 10.0.2.2:8000'),
                onPressed: () => _save(Store.emulator),
              ),
              ActionChip(
                label: const Text('USB · 127.0.0.1:8000'),
                onPressed: () => _save('http://127.0.0.1:8000'),
              ),
            ],
          ),
          const SizedBox(height: 16),
          Row(
            children: [
              Expanded(
                child: OutlinedButton.icon(
                  onPressed: s.health == Health.checking
                      ? null
                      : context.read<SettingsCubit>().check,
                  icon: const Icon(Icons.network_check_rounded),
                  label: const Text('Проверить'),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: FilledButton(
                  onPressed: _save,
                  child: const Text('Сохранить'),
                ),
              ),
            ],
          ),
          const SizedBox(height: 24),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Expanded(
                        child: Text('Сервер', style: t.textTheme.titleMedium),
                      ),
                      switch (s.health) {
                        Health.ok => const StatusBadge(
                          'На связи',
                          color: Brand.lime,
                        ),
                        Health.fail => const StatusBadge(
                          'Нет связи',
                          color: Brand.crimson,
                          onColor: Colors.white,
                        ),
                        Health.checking => const SizedBox.square(
                          dimension: 18,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        ),
                        Health.unknown => const SizedBox(),
                      },
                    ],
                  ),
                  const SizedBox(height: 4),
                  Text(s.base, style: muted),
                  if (s.health == Health.ok) ...[
                    const SizedBox(height: 12),
                    for (final e in s.info.entries)
                      Padding(
                        padding: const EdgeInsets.only(bottom: 4),
                        child: Row(
                          children: [
                            SizedBox(
                              width: 72,
                              child: Text(e.key, style: muted),
                            ),
                            Text('${e.value}', style: t.textTheme.bodyMedium),
                          ],
                        ),
                      ),
                  ],
                  if (s.health == Health.fail) ...[
                    const SizedBox(height: 12),
                    Text(
                      '${s.error}. Сервер запущен? На эмуляторе ПК доступен как 10.0.2.2.',
                      style: t.textTheme.bodyMedium,
                    ),
                  ],
                ],
              ),
            ),
          ),
          const SizedBox(height: 24),
          Text(
            'Kcell Ценники 1.0 · печать ценников A4 для салона',
            style: muted,
          ),
        ],
      ),
    );
  }
}
