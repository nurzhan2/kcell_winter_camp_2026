const _nbsp = ' ';

/// 414996 -> "414 996"
String money(num v) {
  final s = v.round().abs().toString();
  final b = StringBuffer(v < 0 ? '-' : '');
  for (var i = 0; i < s.length; i++) {
    if (i > 0 && (s.length - i) % 3 == 0) b.write(_nbsp);
    b.write(s[i]);
  }
  return b.toString();
}

String symbol(String cur) => switch (cur.toUpperCase()) {
      'KZT' => '₸',
      'RUB' => '₽',
      'USD' => r'$',
      _ => cur,
    };

String price(num v, [String cur = 'KZT']) => '${money(v)}$_nbsp${symbol(cur)}';

String installment(num monthly, int months) => '${money(monthly)} x $months';

String hhmm(DateTime? t) {
  if (t == null) return '';
  String two(int x) => x.toString().padLeft(2, '0');
  final now = DateTime.now();
  final time = '${two(t.hour)}:${two(t.minute)}';
  if (t.year == now.year && t.month == now.month && t.day == now.day) {
    return 'сегодня, $time';
  }
  return '${two(t.day)}.${two(t.month)}, $time';
}

String plural(int n, String one, String few, String many) {
  final m10 = n % 10, m100 = n % 100;
  if (m10 == 1 && m100 != 11) return one;
  if (m10 >= 2 && m10 <= 4 && (m100 < 12 || m100 > 14)) return few;
  return many;
}
