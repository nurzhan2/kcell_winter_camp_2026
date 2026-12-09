import 'package:flutter_test/flutter_test.dart';
import 'package:kcell_pricetags/data/store.dart';
import 'package:kcell_pricetags/features/settings/view/settings_page.dart';
import 'package:mocktail/mocktail.dart';

import 'helpers.dart';

void main() {
  testWidgets('пресет Railway сохраняет адрес и проверяет сервер', (
    tester,
  ) async {
    final api = MockApi();
    var base = Store.emulator;
    when(() => api.base).thenAnswer((_) => base);
    when(() => api.base = any())
        .thenAnswer((i) => base = i.positionalArguments.first);
    when(() => api.health()).thenAnswer((_) async => {'db': 'ok'});
    final store = await memStore();

    await tester.pumpWidget(host(const SettingsPage(), api: api, store: store));
    await tester.pump();
    expect(find.text('На связи'), findsOneWidget);

    await tester.tap(find.text('Railway'));
    await tester.pump();
    expect(base, Store.railway);
    expect(store.base, Store.railway);
    verify(() => api.health()).called(2);
  });

  test('debug по умолчанию смотрит на эмулятор', () {
    expect(Store.defaultBase, Store.emulator);
  });
}
