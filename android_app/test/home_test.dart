import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:kcell_pricetags/data/api.dart';
import 'package:kcell_pricetags/features/home/view/home_page.dart';
import 'package:mocktail/mocktail.dart';

import 'helpers.dart';

void main() {
  Future<void> pump(WidgetTester tester, MockApi api) async {
    tester.view.physicalSize = const Size(1080, 2340);
    tester.view.devicePixelRatio = 2.75;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(
      host(
        // без анимаций: бесконечные контроллеры hero не дают тесту завершиться
        const MediaQuery(
          data: MediaQueryData(disableAnimations: true, size: Size(392, 850)),
          child: HomePage(tilt: Stream.empty()),
        ),
        api: api,
        store: await memStore(),
      ),
    );
    await tester.pump();
    await tester.pump();
  }

  testWidgets('главная: hero, лента шаблонов, счётчик устаревших', (
    tester,
  ) async {
    final api = MockApi();
    when(() => api.templates()).thenAnswer((_) async => [miniTpl, fullTpl]);
    when(() => api.staleProducts()).thenAnswer((_) async => [s25, airpods]);
    await pump(tester, api);

    expect(find.text('Ценники'), findsOneWidget);
    expect(find.text('KCELL · ЦЕННИКИ'), findsWidgets);
    expect(find.text('Печать ценников за минуту'), findsOneWidget);
    expect(find.text('Напечатать'), findsOneWidget);
    expect(find.text('Полный: рассрочка + тариф + QR'), findsOneWidget);
    expect(find.text('Устаревшие ценники'), findsOneWidget);
    expect(find.text('2'), findsOneWidget);
  });

  testWidgets('главная офлайн: без падения, понятные подписи', (tester) async {
    final api = MockApi();
    when(() => api.templates())
        .thenThrow(ApiError('Нет связи с сервером', offline: true));
    when(() => api.staleProducts())
        .thenThrow(ApiError('Нет связи с сервером', offline: true));
    await pump(tester, api);

    expect(
      find.text('Шаблоны появятся, когда сервер будет на связи'),
      findsOneWidget,
    );
    expect(find.text('Нет связи с сервером'), findsOneWidget);
  });
}
