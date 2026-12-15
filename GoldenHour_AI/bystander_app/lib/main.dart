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
        scaffoldBackgroundColor: const Color(0xFFF6F8FC),
        colorScheme: ColorScheme.fromSeed(
          seedColor: const Color(0xFF0D9488),
          primary: const Color(0xFFE11D48),
          secondary: const Color(0xFF0D9488),
          brightness: Brightness.light,
        ),
        useMaterial3: true,
      ),
      home: const SplashScreen(),
    );
  }
}
