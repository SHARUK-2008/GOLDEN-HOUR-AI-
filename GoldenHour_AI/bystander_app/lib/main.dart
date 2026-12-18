import 'package:flutter/material.dart';

import 'screens/splash_screen.dart';

void main() {
  runApp(const GoldenHourBystanderApp());
}

class GoldenHourBystanderApp extends StatelessWidget {
  const GoldenHourBystanderApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'GoldenHour AI — Bystander',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        brightness: Brightness.light,
        scaffoldBackgroundColor: const Color(0xFFFFFDF7),
        colorScheme: ColorScheme.fromSeed(
          seedColor: const Color(0xFFD97706),
          primary: const Color(0xFFD97706),
          secondary: const Color(0xFF1C1917),
          brightness: Brightness.light,
        ),
        useMaterial3: true,
      ),
      home: const SplashScreen(),
    );
  }
}
