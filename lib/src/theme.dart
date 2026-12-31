import 'package:flutter/material.dart';

/// Bumped on every release so the device can tell which build it runs.
const String kNxVersion = '1.0.0';
const int kNxBuild = 10;
const String kNxVersionLabel = 'الإصدار $kNxVersion (build $kNxBuild)';

const kNxBg = Color(0xFF080B12);
const kNxPanel = Color(0xFF0F1520);
const kNxLine = Color(0xFF1D2735);
const kNxGold = Color(0xFFD9B25F);
const kNxGold2 = Color(0xFFF0D795);
const kNxText = Color(0xFFE8ECF3);
const kNxMuted = Color(0xFF93A0B4);

ThemeData nexoraTheme() {
  final base = ThemeData.dark(useMaterial3: true);
  return base.copyWith(
    scaffoldBackgroundColor: kNxBg,
    colorScheme: base.colorScheme.copyWith(
      primary: kNxGold,
      secondary: kNxGold2,
      surface: kNxPanel,
    ),
    appBarTheme: const AppBarTheme(
      backgroundColor: kNxBg,
      elevation: 0,
      foregroundColor: kNxText,
    ),
    textTheme: base.textTheme.apply(bodyColor: kNxText, displayColor: kNxText),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: kNxPanel,
      border: OutlineInputBorder(
        borderRadius: BorderRadius.circular(14),
        borderSide: const BorderSide(color: kNxLine),
      ),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(14),
        borderSide: const BorderSide(color: kNxLine),
      ),
    ),
  );
}
