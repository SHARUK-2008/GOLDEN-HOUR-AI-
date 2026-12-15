import 'dart:math' as math;

import 'package:flutter/material.dart';

/// Soft luminous pearl-white background with drifting pastel medical glow orbs.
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
            Color(0xFFF8FAFC),
            Color(0xFFF0FDFA),
            Color(0xFFFFF1F2),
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
                    top: -100 + math.sin(t) * 26,
                    left: -80 + math.cos(t) * 24,
                    child: _glowOrb(380, const Color(0xFF99F6E4), 0.45),
                  ),
                  Positioned(
                    top: 140 + math.cos(t * 0.8) * 32,
                    right: -110 + math.sin(t * 0.8) * 24,
                    child: _glowOrb(400, const Color(0xFFFECDD3), 0.45),
                  ),
                  Positioned(
                    bottom: -110 + math.sin(t * 1.1) * 24,
                    left: 140 + math.cos(t * 1.1) * 30,
                    child: _glowOrb(360, const Color(0xFFBFDBFE), 0.40),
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
