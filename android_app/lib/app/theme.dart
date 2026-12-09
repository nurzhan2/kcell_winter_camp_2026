import 'package:flutter/material.dart';

// Цвета взяты с самих ценников, см. agents/DESIGN.md.
abstract final class Brand {
  static const purple = Color(0xFF8B2FC9);
  static const deep = Color(0xFF5B2A86);
  static const lime = Color(0xFFB8DC4A);
  static const orange = Color(0xFFF26F21);
  static const crimson = Color(0xFFE0245E);
  static const bg = Color(0xFFF6F5F8);
  static const text = Color(0xFF16121D);
  static const muted = Color(0xFF6B6478);
  static const line = Color(0xFFE6E3EB);
}

const tabular = [FontFeature.tabularFigures()];

ThemeData buildTheme(Brightness b) {
  final dark = b == Brightness.dark;
  final scheme = ColorScheme.fromSeed(seedColor: Brand.purple, brightness: b)
      .copyWith(
        primary: dark ? const Color(0xFFC08AEB) : Brand.purple,
        onPrimary: dark ? const Color(0xFF2A0A44) : Colors.white,
        secondary: dark ? const Color(0xFFB79AD6) : Brand.deep,
        tertiary: Brand.lime,
        onTertiary: Brand.text,
        error: Brand.crimson,
        surface: dark ? const Color(0xFF1B1722) : Colors.white,
        onSurface: dark ? const Color(0xFFEDEAF2) : Brand.text,
        onSurfaceVariant: dark ? const Color(0xFFA9A2B6) : Brand.muted,
        outlineVariant: dark ? const Color(0xFF2E2838) : Brand.line,
        surfaceContainerLowest: dark ? const Color(0xFF121016) : Brand.bg,
      );

  // 4 размера: 22 / 16 / 14 / 12
  const t22 = TextStyle(
    fontSize: 22,
    fontWeight: FontWeight.w700,
    height: 1.25,
  );
  const t16 = TextStyle(fontSize: 16, fontWeight: FontWeight.w500, height: 1.3);
  const t14 = TextStyle(
    fontSize: 14,
    fontWeight: FontWeight.w400,
    height: 1.35,
  );
  const t12 = TextStyle(fontSize: 12, fontWeight: FontWeight.w500, height: 1.3);
  final text = const TextTheme(
    headlineSmall: t22,
    titleLarge: t22,
    titleMedium: t16,
    titleSmall: t14,
    bodyLarge: t16,
    bodyMedium: t14,
    bodySmall: t12,
    labelLarge: TextStyle(fontSize: 14, fontWeight: FontWeight.w600),
    labelMedium: t12,
    labelSmall: t12,
  ).apply(bodyColor: scheme.onSurface, displayColor: scheme.onSurface);

  const r12 = RoundedRectangleBorder(
    borderRadius: BorderRadius.all(Radius.circular(12)),
  );
  const btnSize = Size(64, 48);

  return ThemeData(
    useMaterial3: true,
    colorScheme: scheme,
    textTheme: text,
    scaffoldBackgroundColor: scheme.surfaceContainerLowest,
    appBarTheme: AppBarTheme(
      backgroundColor: scheme.surfaceContainerLowest,
      surfaceTintColor: Colors.transparent,
      scrolledUnderElevation: 0,
      titleTextStyle: text.titleLarge,
    ),
    cardTheme: CardThemeData(
      elevation: 0,
      margin: EdgeInsets.zero,
      color: scheme.surface,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(12),
        side: BorderSide(color: scheme.outlineVariant),
      ),
    ),
    dividerTheme: DividerThemeData(color: scheme.outlineVariant, space: 1),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(minimumSize: btnSize, shape: r12),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        minimumSize: btnSize,
        shape: r12,
        side: BorderSide(color: scheme.outlineVariant),
      ),
    ),
    textButtonTheme: TextButtonThemeData(
      style: TextButton.styleFrom(shape: r12),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: scheme.surface,
      border: OutlineInputBorder(
        borderRadius: BorderRadius.circular(12),
        borderSide: BorderSide(color: scheme.outlineVariant),
      ),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(12),
        borderSide: BorderSide(color: scheme.outlineVariant),
      ),
    ),
    navigationBarTheme: NavigationBarThemeData(
      backgroundColor: scheme.surface,
      surfaceTintColor: Colors.transparent,
      indicatorColor: scheme.primary.withValues(alpha: dark ? .24 : .12),
      indicatorShape: r12,
      height: 68,
      labelTextStyle: WidgetStatePropertyAll(text.labelMedium),
    ),
    bottomSheetTheme: BottomSheetThemeData(
      backgroundColor: scheme.surface,
      surfaceTintColor: Colors.transparent,
      showDragHandle: true,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(16)),
      ),
    ),
    snackBarTheme: const SnackBarThemeData(
      behavior: SnackBarBehavior.floating,
      shape: r12,
    ),
    chipTheme: const ChipThemeData(shape: r12),
    segmentedButtonTheme: SegmentedButtonThemeData(
      style: SegmentedButton.styleFrom(minimumSize: btnSize, shape: r12),
    ),
    dialogTheme: const DialogThemeData(
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.all(Radius.circular(16)),
      ),
    ),
    pageTransitionsTheme: const PageTransitionsTheme(
      builders: {
        TargetPlatform.android: PredictiveBackPageTransitionsBuilder(),
      },
    ),
  );
}
