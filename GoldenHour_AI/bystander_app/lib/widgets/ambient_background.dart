import 'dart:math' as math;

import 'package:flutter/material.dart';

/// Luminous white & champagne-gold background with drifting warm glow orbs.
class AmbientBackground extends StatefulWidget {
  final Widget child;

  const AmbientBackground({super.key, required this.child});

  @override
  State<AmbientBackground> createState() => _AmbientBackgroundState();
}

class _AmbientBackgroundState extends State<AmbientBackground>
    with SingleTickerProviderStateMixin {
  late final AnimationController _controller;

  @override
  void initState() {
    super.initState();
    _controller = AnimationController(
      vsync: this,
      duration: const Duration(seconds: 16),
    )..repeat();
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      decoration: const BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [
            Color(0xFFFFFFFF),
            Color(0xFFFFFDF7),
            Color(0xFFFEF9EE),
          ],
        ),
      ),
      child: Stack(
        children: [
          AnimatedBuilder(
            animation: _controller,
            builder: (context, _) {
              final t = _controller.value * 2 * math.pi;
              return Stack(
                children: [
                  Positioned(
                    top: -100 + math.sin(t) * 28,
                    left: -80 + math.cos(t) * 24,
                    child: _glowOrb(380, const Color(0xFFFDE68A), 0.55),
                  ),
                  Positioned(
                    top: 150 + math.cos(t * 0.8) * 32,
                    right: -110 + math.sin(t * 0.8) * 24,
                    child: _glowOrb(400, const Color(0xFFFBBF24), 0.28),
                  ),
                  Positioned(
                    bottom: -110 + math.sin(t * 1.1) * 24,
                    left: 140 + math.cos(t * 1.1) * 30,
                    child: _glowOrb(360, const Color(0xFFFEF3C7), 0.65),
                  ),
                ],
              );
            },
          ),
          widget.child,
        ],
      ),
    );
  }

  Widget _glowOrb(double size, Color color, double opacity) {
    return IgnorePointer(
      child: Container(
        width: size,
        height: size,
        decoration: BoxDecoration(
          shape: BoxShape.circle,
          gradient: RadialGradient(
            colors: [
              color.withValues(alpha: opacity),
              color.withValues(alpha: 0.0),
            ],
          ),
        ),
      ),
    );
  }
}
