import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:kcell_pricetags/data/api.dart';
import 'package:kcell_pricetags/features/products/bloc/selection_cubit.dart';
import 'package:kcell_pricetags/features/products/view/products_page.dart';
import 'package:mocktail/mocktail.dart';

import 'helpers.dart';

void main() {
  late MockApi api;

  setUp(() => api = MockApi());

  testWidgets('список товаров: цены, рассрочка, выбор и копии', (tester) async {
    when(() => api.products(search: any(named: 'search')))
        .thenAnswer((_) async => [s25, airpods]);
    final sel = SelectionCubit();
    await tester.pumpWidget(
      host(const ProductsPage(), api: api, store: await memStore(), sel: sel),
    );
    await tester.pump();

    expect(find.text('Samsung Galaxy S25 FE 5G White, 128 GB'), findsOneWidget);
    expect(find.text('414 996 ₸'), findsOneWidget);
    expect(find.text('69 166 x 6'), findsOneWidget);
    expect(find.textContaining('Выбрано'), findsNothing);

    await tester.tap(find.text('Samsung Galaxy S25 FE 5G White, 128 GB'));
    await tester.pump();
    expect(find.text('Выбрано 1'), findsOneWidget);

    await tester.tap(find.byTooltip('Больше'));
    await tester.pump();
    await tester.tap(find.byTooltip('Больше'));
    await tester.pump();
    expect(sel.copiesOf(s25.id), 3);
    expect(find.text('3 ценника'), findsOneWidget);

    await tester.tap(find.text('Сбросить'));
    await tester.pump();
    expect(sel.state, isEmpty);
  });

  testWidgets('нет сети: ошибка с кнопкой «Повторить»', (tester) async {
    when(() => api.products(search: any(named: 'search')))
        .thenThrow(ApiError('Нет связи с сервером', offline: true));
    await tester.pumpWidget(
      host(const ProductsPage(), api: api, store: await memStore()),
    );
    await tester.pump();

    expect(find.text('Нет связи с сервером'), findsOneWidget);
    when(() => api.products(search: any(named: 'search')))
        .thenAnswer((_) async => [airpods]);
    await tester.tap(find.widgetWithText(OutlinedButton, 'Повторить'));
    await tester.pump();
    await tester.pump();
    expect(find.text(airpods.name), findsOneWidget);
  });

  testWidgets('пустой поиск', (tester) async {
    when(() => api.products(search: any(named: 'search')))
        .thenAnswer((_) async => []);
    await tester.pumpWidget(
      host(const ProductsPage(), api: api, store: await memStore()),
    );
    await tester.pump();
    expect(find.text('Товаров пока нет'), findsOneWidget);
  });
}
