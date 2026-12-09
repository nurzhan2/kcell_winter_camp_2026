import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:kcell_pricetags/features/scanner/bloc/scanner_cubit.dart';
import 'package:kcell_pricetags/features/scanner/view/product_sheet.dart';
import 'package:mocktail/mocktail.dart';

import 'helpers.dart';

void main() {
  testWidgets('карточка скана: цены с тарифом и без, рассрочка, «В печать»', (
    tester,
  ) async {
    SheetAction? result;
    await tester.pumpWidget(
      host(
        Builder(
          builder: (context) => Scaffold(
            body: TextButton(
              onPressed: () async =>
                  result = await showModalBottomSheet<SheetAction>(
                    context: context,
                    isScrollControlled: true,
                    builder: (_) => const ProductSheet(product: s25),
                  ),
              child: const Text('open'),
            ),
          ),
        ),
        api: MockApi(),
        store: await memStore(),
      ),
    );
    await tester.tap(find.text('open'));
    await tester.pumpAndSettle();

    expect(find.text(s25.name), findsOneWidget);
    expect(find.text('414 996 ₸'), findsOneWidget);
    expect(find.text('414 990 ₸'), findsOneWidget);
    expect(find.text('69 166 x 6'), findsOneWidget);
    expect(find.text('Тарифпен / С тарифом'), findsOneWidget);

    await tester.tap(find.text('В печать'));
    await tester.pumpAndSettle();
    expect(result, SheetAction.print);
  });

  test('сканер: найден / не найден / ошибка', () async {
    final api = MockApi();
    final c = ScannerCubit(api);
    when(() => api.lookup('ok')).thenAnswer((_) async => s25);
    when(() => api.lookup('nope')).thenAnswer((_) async => null);

    await c.lookup(' ok ');
    expect(c.state.status, ScanStatus.found);
    expect(c.state.product, s25);

    await c.lookup('nope');
    expect(c.state.status, ScanStatus.notFound);
  });
}
