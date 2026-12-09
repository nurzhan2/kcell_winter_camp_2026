import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:kcell_pricetags/data/api.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:kcell_pricetags/data/models.dart';
import 'package:kcell_pricetags/features/products/bloc/selection_cubit.dart';
import 'package:kcell_pricetags/features/products/view/products_page.dart';
import 'package:kcell_pricetags/features/scanner/view/product_sheet.dart';
import 'package:mocktail/mocktail.dart';

import 'helpers.dart';

final staleS25 = s25.withStale(
  const Stale(
    old: Prices(price: 389990, base: 389990, monthly: 64998, months: 6),
    now: Prices(price: 414996, base: 414990, monthly: 69166, months: 6),
    copies: 3,
  ),
);

void main() {
  test('контракт API: stale {old, new} с ценами и рассрочкой', () {
    final p = Product.fromJson({
      'id': 'airpods',
      'name': 'AirPods',
      'data': {'price_with_tariff': 89988},
      'stale': {
        'old': {
          'price_with_tariff': 96012,
          'price_without_tariff': 95990,
          'installment': {'monthly_payment': 8001, 'months': 12},
        },
        'new': {
          'price_with_tariff': 89988,
          'price_without_tariff': 89990,
          'installment': {'monthly_payment': 7499, 'months': 12},
        },
      },
    });
    expect(p.stale!.old.price, 96012);
    expect(p.stale!.now.monthly, 7499);
    expect(staleText(p.stale!), 'было 96 012 ₸, стало 89 988 ₸');
    expect(
      Product.fromJson({'id': 'x', 'name': 'X', 'stale': null}).stale,
      isNull,
    );
  });

  test('сменилась только рассрочка', () {
    const s = Stale(
      old: Prices(price: 100, monthly: 10, months: 12),
      now: Prices(price: 100, monthly: 12, months: 10),
    );
    expect(staleText(s), 'рассрочка: было 10 x 12, стало 12 x 10');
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
    expect(
      sel.copiesOf(staleS25.id),
      3,
    ); // сколько висит, столько и перепечатать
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

  test('ошибка сервера в списке товаров: понятное сообщение, а не ParallelWaitError', () async {
    final dio = Dio();
    dio.httpClientAdapter = _Status400();
    final api = Api('http://x', dio: dio);
    expect(
      () => api.products(),
      throwsA(
        isA<ApiError>().having(
          (e) => e.message,
          'message',
          'Ошибка сервера (400)',
        ),
      ),
    );
  });
}

class _Status400 implements HttpClientAdapter {
  @override
  Future<ResponseBody> fetch(
    RequestOptions o,
    Stream<List<int>>? body,
    Future<void>? cancel,
  ) async => ResponseBody.fromString('Bad Request', 400);

  @override
  void close({bool force = false}) {}
}
