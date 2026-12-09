import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:kcell_pricetags/app/theme.dart';
import 'package:kcell_pricetags/data/api.dart';
import 'package:kcell_pricetags/data/models.dart';
import 'package:kcell_pricetags/data/store.dart';
import 'package:kcell_pricetags/features/products/bloc/selection_cubit.dart';
import 'package:mocktail/mocktail.dart';
import 'package:shared_preferences/shared_preferences.dart';

class MockApi extends Mock implements Api {}

const s25 = Product(
  id: 'samsung-galaxy-s25-fe-128-white',
  name: 'Samsung Galaxy S25 FE 5G White, 128 GB',
  price: 414996,
  priceBase: 414990,
  monthly: 69166,
  months: 6,
  minutes: 120,
  gb: 30,
  qr: 'https://activ.kz/shop/shorturl/yvFZiX/',
);

const airpods = Product(
  id: 'apple-airpods-5-white',
  name: 'Apple AirPods 5 with Wireless Charging Case White',
  price: 96012,
  priceBase: 95990,
  monthly: 8001,
  months: 12,
);

const fullTpl = TagTemplate(
  slug: 'full-installment',
  name: 'Полный: рассрочка + тариф + QR',
  width: 85,
  height: 67,
);
const miniTpl = TagTemplate(
  slug: 'mini-qr',
  name: 'Мини: название + QR',
  width: 25,
  height: 28,
);

Future<Store> memStore([Map<String, Object> values = const {}]) async {
  SharedPreferences.setMockInitialValues(values);
  return Store(await SharedPreferences.getInstance());
}

Widget host(
  Widget child, {
  required Api api,
  required Store store,
  SelectionCubit? sel,
}) => MultiRepositoryProvider(
  providers: [
    RepositoryProvider.value(value: api),
    RepositoryProvider.value(value: store),
  ],
  child: BlocProvider(
    create: (_) => sel ?? SelectionCubit(),
    child: MaterialApp(theme: buildTheme(Brightness.light), home: child),
  ),
);
