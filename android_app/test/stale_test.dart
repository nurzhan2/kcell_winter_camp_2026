import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:kcell_pricetags/data/models.dart';
import 'package:kcell_pricetags/data/stale_mock.dart';
import 'package:kcell_pricetags/features/products/bloc/selection_cubit.dart';
import 'package:kcell_pricetags/features/products/view/products_page.dart';
import 'package:kcell_pricetags/features/scanner/view/product_sheet.dart';
import 'package:mocktail/mocktail.dart';

import 'helpers.dart';

final staleS25 = s25.withStale(const Stale(389990, 414996));

void main() {
  test('контракт: stale {old, new} из lookup', () {
    final p = Product.fromJson({
      'id': 'x',
      'name': 'X',
      'data': {'price_with_tariff': 10},
      'stale': {'old': 9, 'new': 10},
    });
    expect(p.stale, const Stale(9, 10));
    // ключ stale есть, но null: сервер говорит «актуален», мок не вмешивается
    expect(
      StaleMock.apply(Product.fromJson({'id': 'x', 'name': 'X'}), {
        'stale': null,
      }).stale,
      isNull,
    );
  });

  test('мок детерминированный: старая цена ниже текущей', () {
    final id = ['a', 'b', 'c', 'd', 'e', 'f'].firstWhere(StaleMock.isStale);
    final p = StaleMock.apply(
      Product(id: id, name: 'X', price: 414996),
      const {},
    );
    expect(p.stale, const Stale(385996, 414996));
    expect(
      StaleMock.apply(
        Product(id: id, name: 'X', price: 414996),
        const {},
      ).stale,
      p.stale,
    );
  });

  testWidgets('скан устаревшего ценника: красная плашка и «Перепечатать»', (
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
                    builder: (_) => ProductSheet(product: staleS25),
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

    expect(find.text('Цена изменилась'), findsOneWidget);
    expect(find.text('было 389 990 ₸, стало 414 996 ₸'), findsOneWidget);
    expect(find.text('В печать'), findsNothing);

    await tester.tap(find.text('Перепечатать'));
    await tester.pumpAndSettle();
    expect(result, SheetAction.print);
  });

  testWidgets('товары: бейдж «Устарел», фильтр и «Выбрать все»', (
    tester,
  ) async {
    final api = MockApi();
    when(() => api.products(search: any(named: 'search')))
        .thenAnswer((_) async => [staleS25, airpods]);
    when(() => api.staleProducts(search: any(named: 'search')))
        .thenAnswer((_) async => [staleS25]);
    final sel = SelectionCubit();
    await tester.pumpWidget(
      host(const ProductsPage(), api: api, store: await memStore(), sel: sel),
    );
    await tester.pump();

    expect(find.text('Устарел'), findsOneWidget);
    expect(find.text(airpods.name), findsOneWidget);

    await tester.tap(find.text('Только устаревшие'));
    await tester.pump();
    await tester.pump();
    expect(find.text(airpods.name), findsNothing);
    expect(find.text(staleS25.name), findsOneWidget);

    await tester.tap(find.text('Выбрать все 1'));
    await tester.pump();
    expect(sel.has(staleS25.id), isTrue);
    expect(find.text('Выбрано 1'), findsOneWidget);
  });

  testWidgets('фильтр без устаревших: «Все ценники актуальны»', (tester) async {
    final api = MockApi();
    when(() => api.products(search: any(named: 'search')))
        .thenAnswer((_) async => [airpods]);
    when(() => api.staleProducts(search: any(named: 'search')))
        .thenAnswer((_) async => []);
    await tester.pumpWidget(
      host(const ProductsPage(), api: api, store: await memStore()),
    );
    await tester.pump();
    await tester.tap(find.text('Только устаревшие'));
    await tester.pump();
    await tester.pump();
    expect(find.text('Все ценники актуальны'), findsOneWidget);
  });
}
