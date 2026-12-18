import 'dart:async';
import 'dart:math' as math;

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';

class SensorSample {
  final double gForce;
  final double rotationRadS;

  const SensorSample({
    required this.gForce,
    required this.rotationRadS,
  });
}

/// Native Android accelerometer + gyroscope stream and SMS launcher.
class SensorService {
  static const EventChannel _sensorChannel =
      EventChannel('com.goldenhourai.bystander_app/sensors');
  static const MethodChannel _smsChannel =
      MethodChannel('com.goldenhourai.bystander_app/sms');

  Stream<SensorSample> get sensorStream {
    if (kIsWeb || defaultTargetPlatform != TargetPlatform.android) {
      return const Stream.empty();
    }
    return _sensorChannel.receiveBroadcastStream().map((event) {
      final map = Map<Object?, Object?>.from(event as Map);
      final ax = (map['ax'] as num?)?.toDouble() ?? 0.0;
      final ay = (map['ay'] as num?)?.toDouble() ?? 0.0;
      final az = (map['az'] as num?)?.toDouble() ?? 9.81;
      final gx = (map['gx'] as num?)?.toDouble() ?? 0.0;
      final gy = (map['gy'] as num?)?.toDouble() ?? 0.0;
      final gz = (map['gz'] as num?)?.toDouble() ?? 0.0;

      final gForce = math.sqrt(ax * ax + ay * ay + az * az) / 9.81;
      final rotation = math.sqrt(gx * gx + gy * gy + gz * gz);
      return SensorSample(gForce: gForce, rotationRadS: rotation);
    }).handleError((_) {});
  }

  Future<bool> sendFamilySms({
    required List<String> phones,
    required String body,
  }) async {
    if (phones.isEmpty || kIsWeb || defaultTargetPlatform != TargetPlatform.android) {
      return false;
    }
    try {
      final result = await _smsChannel.invokeMethod<bool>('sendSms', {
        'phones': phones.join(';'),
        'body': body,
      });
      return result ?? false;
    } catch (_) {
      return false;
    }
  }
}
