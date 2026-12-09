import 'models.dart';

/// Мок «ценник устарел», пока на сервере нет /api/products/stale/ и поля stale.
/// Детерминированный: одни и те же товары всегда помечены, старая цена ниже
/// текущей на ~7% (так выглядит подорожание, которое надо срочно перепечатать).
abstract final class StaleMock {
  static bool isStale(String id) =>
      id.codeUnits.fold(0, (a, c) => a + c) % 3 == 0;

  static Stale? of(Product p) {
    if (!isStale(p.id) || p.price <= 0) return null;
    final delta = (p.price * .07 / 1000).round() * 1000;
    return Stale(p.price - (delta == 0 ? 1000 : delta), p.price);
  }

  /// Товар с сервера без ключа stale получает мок-значение.
  static Product apply(Product p, Map raw) =>
      raw.containsKey('stale') ? p : p.withStale(of(p));
}
