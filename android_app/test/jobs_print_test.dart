import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:kcell_pricetags/data/api.dart';
import 'package:kcell_pricetags/data/format.dart';
import 'package:kcell_pricetags/data/models.dart';
import 'package:kcell_pricetags/features/jobs/view/jobs_page.dart';
import 'package:kcell_pricetags/features/print/bloc/print_cubit.dart';
import 'package:kcell_pricetags/features/print/view/print_page.dart';
import 'package:kcell_pricetags/features/products/bloc/selection_cubit.dart';
import 'package:mocktail/mocktail.dart';

import 'helpers.dart';

void main() {
  late MockApi api;

  setUp(() {
    api = MockApi();
    when(() => api.templates()).thenAnswer((_) async => [miniTpl, fullTpl]);
  });

  testWidgets('задания: статусы и офлайн с локальной историей', (tester) async {
    final store = await memStore();
    await store.saveJob(
      PrintJob(
        id: 'a1',
        status: JobStatus.done,
        template: 'full-installment',
        tags: 12,
        pages: 2,
        created: DateTime.now(),
      ),
    );
    when(() => api.jobs())
        .thenThrow(ApiError('Нет связи с сервером', offline: true));

    await tester.pumpWidget(host(const JobsPage(), api: api, store: store));
    await tester.pump();

    expect(find.text('Офлайн: показана история с телефона'), findsOneWidget);
    expect(find.text('Готово'), findsOneWidget);
    expect(find.textContaining('12 ценников · 2 листа'), findsOneWidget);
    expect(find.byTooltip('Печать ещё раз'), findsOneWidget);
  });

  testWidgets('задания с сервера: имя шаблона и ошибка', (tester) async {
    when(() => api.jobs()).thenAnswer(
      (_) async => [
        PrintJob(
          id: 'b',
          status: JobStatus.failed,
          template: 'mini-qr',
          created: DateTime.now(),
        ),
      ],
    );
    await tester.pumpWidget(
      host(const JobsPage(), api: api, store: await memStore()),
    );
    await tester.pump();
    await tester.pump();
    expect(find.text('Мини: название + QR'), findsOneWidget);
    expect(find.text('Ошибка'), findsOneWidget);
  });

  testWidgets('печать: шаблон по умолчанию, итог и листы', (tester) async {
    final sel = SelectionCubit()
      ..add(s25, 4)
      ..add(airpods, 2);
    await tester.pumpWidget(
      host(
        const PrintPage(preview: false),
        api: api,
        store: await memStore(),
        sel: sel,
      ),
    );
    await tester.pump();

    expect(find.text('6 ценников'), findsOneWidget);
    // 85x67 на A4: 2 колонки x 4 ряда
    expect(find.text('A4 · 1 лист · по 8 на листе'), findsOneWidget);
    expect(find.text('Сформировать PDF'), findsOneWidget);

    await tester.tap(find.text('Мини: название + QR'));
    await tester.pump();
    expect(find.text('A4 · 1 лист · по 63 на листе'), findsOneWidget);
  });

  testWidgets('печать: пустая пачка', (tester) async {
    await tester.pumpWidget(
      host(const PrintPage(preview: false), api: api, store: await memStore()),
    );
    await tester.pump();
    expect(find.text('Пачка пуста'), findsOneWidget);
  });

  test('формат денег и раскладка', () {
    expect(price(414996), '414 996 ₸');
    expect(installment(8001, 12), '8 001 x 12');
    expect(perPage(fullTpl, 'A4'), 8);
    expect(
      perPage(
        const TagTemplate(slug: 'x', name: 'x', width: 300, height: 10),
        'A4',
      ),
      0,
    );
    expect(PrintRequest(template: 'x', items: const {'a': 2, 'b': 3}).total, 5);
  });
}
