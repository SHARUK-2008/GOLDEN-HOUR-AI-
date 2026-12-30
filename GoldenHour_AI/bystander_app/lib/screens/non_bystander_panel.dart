import 'dart:async';

import 'package:flutter/material.dart';

import '../models/emergency_models.dart';
import '../services/bystander_api_service.dart';
import '../services/sensor_service.dart';
import '../widgets/glass_container.dart';

class FamilyContactEntry {
  final String name;
  final String phone;

  const FamilyContactEntry({required this.name, required this.phone});

  Map<String, String> toJson() => {'name': name, 'phone': phone};
}

class NonBystanderPanel extends StatefulWidget {
  final BystanderApiService api;
  final double latitude;
  final double longitude;
  final void Function(EmergencyRecord emergency) onAutoSosDispatched;

  const NonBystanderPanel({
    super.key,
    required this.api,
    required this.latitude,
    required this.longitude,
    required this.onAutoSosDispatched,
  });

  @override
  State<NonBystanderPanel> createState() => _NonBystanderPanelState();
}

class _NonBystanderPanelState extends State<NonBystanderPanel> {
  final SensorService _sensorService = SensorService();
  final TextEditingController _nameController = TextEditingController();
  final TextEditingController _phoneController = TextEditingController();

  final List<FamilyContactEntry> _contacts = [];

  StreamSubscription<SensorSample>? _sensorSub;
  bool _guardActive = false; // P0.4: explicit opt-in (automatic detection OFF by default)
  double _currentG = 1.0;
  double _currentRot = 0.0;

  bool _countdownActive = false;
  int _secondsLeft = 3;
  Timer? _countdownTimer;
  double _triggerG = 3.4;
  double _triggerRot = 4.2;
  String _triggerSource = 'accelerometer_gyroscope_impact';

  bool _sendingSos = false;
  String? _smsSentMessage;
  String? _error;

  static const Color _ink = Color(0xFF1C1917);
  static const Color _slate = Color(0xFF57534E);
  static const Color _gold = Color(0xFFD97706);

  @override
  void initState() {
    super.initState();
    _sensorSub = _sensorService.sensorStream.listen((sample) {
      if (!mounted) return;
      setState(() {
        _currentG = sample.gForce;
        _currentRot = sample.rotationRadS;
      });
      if (_guardActive &&
          !_countdownActive &&
          !_sendingSos &&
          (sample.gForce >= 2.5 || sample.rotationRadS >= 3.5)) {
        _startCancelCountdown(
          source: 'accelerometer_gyroscope_impact',
          gForce: sample.gForce,
          rotation: sample.rotationRadS,
        );
      }
    });
  }

  @override
  void dispose() {
    _sensorSub?.cancel();
    _countdownTimer?.cancel();
    _nameController.dispose();
    _phoneController.dispose();
    super.dispose();
  }

  void _addContact() {
    final name = _nameController.text.trim();
    final phone = _phoneController.text.trim();
    if (name.isEmpty || phone.length < 5) {
      setState(() => _error = 'Enter a valid family contact name and phone number.');
      return;
    }
    setState(() {
      _contacts.add(FamilyContactEntry(name: name, phone: phone));
      _nameController.clear();
      _phoneController.clear();
      _error = null;
    });
  }

  void _startCancelCountdown({
    required String source,
    required double gForce,
    required double rotation,
  }) {
    _countdownTimer?.cancel();
    setState(() {
      _countdownActive = true;
      _secondsLeft = 3;
      _triggerSource = source;
      _triggerG = gForce;
      _triggerRot = rotation;
      _smsSentMessage = null;
      _error = null;
    });

    _countdownTimer = Timer.periodic(const Duration(seconds: 1), (timer) {
      if (!mounted) {
        timer.cancel();
        return;
      }
      if (_secondsLeft <= 1) {
        timer.cancel();
        setState(() => _countdownActive = false);
        _dispatchAutoSos();
      } else {
        setState(() => _secondsLeft -= 1);
      }
    });
  }

  void _cancelSos() {
    _countdownTimer?.cancel();
    setState(() {
      _countdownActive = false;
      _secondsLeft = 3;
    });
  }

  Future<void> _dispatchAutoSos() async {
    setState(() {
      _sendingSos = true;
      _error = null;
    });
    try {
      final res = await widget.api.triggerAutoSos(
        triggerSource: _triggerSource,
        latitude: widget.latitude,
        longitude: widget.longitude,
        peakGForce: _triggerG,
        peakRotationRadS: _triggerRot,
        familyContacts: _contacts.map((c) => c.toJson()).toList(),
      );
      final emergency =
          EmergencyRecord.fromJson(res['emergency'] as Map<String, dynamic>);
      final smsText = res['sms_message'] as String;

      await _sensorService.sendFamilySms(
        phones: _contacts.map((c) => c.phone).toList(),
        body: smsText,
      );

      if (!mounted) return;
      setState(() {
        _smsSentMessage = smsText;
      });
      widget.onAutoSosDispatched(emergency);
    } catch (e) {
      if (!mounted) return;
      setState(() => _error = e.toString().replaceFirst('Exception: ', ''));
    } finally {
      if (mounted) {
        setState(() => _sendingSos = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (_countdownActive) _buildCountdownAlert(),
        if (_countdownActive) const SizedBox(height: 16),
        GlassContainer(
          padding: const EdgeInsets.all(22),
          borderRadius: 26,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Row(
                children: [
                  Container(
                    padding: const EdgeInsets.all(10),
                    decoration: BoxDecoration(
                      color: const Color(0xFFFEF3C7),
                      borderRadius: BorderRadius.circular(12),
                    ),
                    child: const Icon(Icons.directions_car_rounded, color: _gold),
                  ),
                  const SizedBox(width: 12),
                  const Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'Non-Bystander Mode (Solo / Driving)',
                          style: TextStyle(
                            color: _ink,
                            fontSize: 18,
                            fontWeight: FontWeight.w800,
                          ),
                        ),
                        Text(
                          'Accelerometer & Gyroscope crash/fall guard with 3s cancel window.',
                          style: TextStyle(color: _slate, fontSize: 12.5),
                        ),
                      ],
                    ),
                  ),
                  Switch(
                    value: _guardActive,
                    activeThumbColor: _gold,
                    onChanged: (v) => setState(() => _guardActive = v),
                  ),
                ],
              ),
              const SizedBox(height: 16),
              Container(
                padding: const EdgeInsets.all(14),
                decoration: BoxDecoration(
                  color: const Color(0xFFFFFBEB),
                  borderRadius: BorderRadius.circular(14),
                  border: Border.all(color: const Color(0xFFFDE68A)),
                ),
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.spaceAround,
                  children: [
                    _telemetryStat('Accelerometer', '${_currentG.toStringAsFixed(2)} g', 'Trigger ≥ 2.5g'),
                    _telemetryStat('Gyroscope', '${_currentRot.toStringAsFixed(2)} rad/s', 'Trigger ≥ 3.5'),
                    _telemetryStat('Guard Status', _guardActive ? 'ARMED' : 'PAUSED', '3s Cancel'),
                  ],
                ),
              ),
              const SizedBox(height: 14),
              ElevatedButton.icon(
                onPressed: (_countdownActive || _sendingSos)
                    ? null
                    : () => _startCancelCountdown(
                          source: 'simulated_crash_or_fall',
                          gForce: 3.4,
                          rotation: 4.2,
                        ),
                style: ElevatedButton.styleFrom(
                  backgroundColor: const Color(0xFFE11D48),
                  foregroundColor: Colors.white,
                  padding: const EdgeInsets.symmetric(vertical: 14),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(14),
                  ),
                ),
                icon: const Icon(Icons.warning_amber_rounded),
                label: Text(
                  _sendingSos
                      ? 'Sending Auto-SOS & Family SMS...'
                      : 'Simulate Crash / Fall Impact (Test 3s Alert)',
                  style: const TextStyle(fontWeight: FontWeight.w800),
                ),
              ),
            ],
          ),
        ),
        const SizedBox(height: 16),
        GlassContainer(
          padding: const EdgeInsets.all(22),
          borderRadius: 26,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const Text(
                'Stored Family Emergency Contacts (SMS + GPS)',
                style: TextStyle(
                  color: _ink,
                  fontSize: 16.5,
                  fontWeight: FontWeight.w800,
                ),
              ),
              const SizedBox(height: 10),
              ..._contacts.asMap().entries.map(
                    (entry) => Container(
                      margin: const EdgeInsets.only(bottom: 8),
                      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
                      decoration: BoxDecoration(
                        color: Colors.white,
                        borderRadius: BorderRadius.circular(12),
                        border: Border.all(color: const Color(0xFFFDE68A)),
                      ),
                      child: Row(
                        children: [
                          const Icon(Icons.contact_phone_rounded, color: _gold, size: 18),
                          const SizedBox(width: 10),
                          Expanded(
                            child: Text(
                              '${entry.value.name} • ${entry.value.phone}',
                              style: const TextStyle(
                                color: _ink,
                                fontWeight: FontWeight.w600,
                                fontSize: 13.5,
                              ),
                            ),
                          ),
                          IconButton(
                            icon: const Icon(Icons.delete_outline_rounded, size: 18, color: _slate),
                            onPressed: () => setState(() => _contacts.removeAt(entry.key)),
                          ),
                        ],
                      ),
                    ),
                  ),
              const SizedBox(height: 8),
              Row(
                children: [
                  Expanded(
                    child: TextField(
                      controller: _nameController,
                      decoration: InputDecoration(
                        labelText: 'Family Name',
                        filled: true,
                        fillColor: Colors.white,
                        border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
                      ),
                    ),
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: TextField(
                      controller: _phoneController,
                      keyboardType: TextInputType.phone,
                      decoration: InputDecoration(
                        labelText: 'Phone (+91...)',
                        filled: true,
                        fillColor: Colors.white,
                        border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
                      ),
                    ),
                  ),
                  const SizedBox(width: 8),
                  FilledButton(
                    onPressed: _addContact,
                    style: FilledButton.styleFrom(
                      backgroundColor: _gold,
                      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 16),
                    ),
                    child: const Text('Add', style: TextStyle(fontWeight: FontWeight.w800)),
                  ),
                ],
              ),
              if (_error != null) ...[
                const SizedBox(height: 10),
                Text(_error!, style: const TextStyle(color: Color(0xFFBE123C), fontSize: 12.5)),
              ],
              if (_smsSentMessage != null) ...[
                const SizedBox(height: 12),
                Container(
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: const Color(0xFFFEF3C7),
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(color: _gold),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text(
                        'TEST SOS SENT · FAMILY SMS UNVERIFIED (Pending user confirmation in SMS app)',
                        style: TextStyle(
                          color: Color(0xFF92400E),
                          fontWeight: FontWeight.w800,
                          fontSize: 11,
                        ),
                      ),
                      const SizedBox(height: 4),
                      Text(
                        _smsSentMessage!,
                        style: const TextStyle(color: _ink, fontSize: 12.5),
                      ),
                    ],
                  ),
                ),
              ],
            ],
          ),
        ),
      ],
    );
  }

  Widget _telemetryStat(String label, String value, String sub) {
    return Column(
      children: [
        Text(label, style: const TextStyle(color: _slate, fontSize: 11, fontWeight: FontWeight.w700)),
        const SizedBox(height: 2),
        Text(value, style: const TextStyle(color: _ink, fontSize: 16, fontWeight: FontWeight.w900)),
        Text(sub, style: const TextStyle(color: Color(0xFF92400E), fontSize: 10.5, fontWeight: FontWeight.w600)),
      ],
    );
  }

  Widget _buildCountdownAlert() {
    return Container(
      padding: const EdgeInsets.all(22),
      decoration: BoxDecoration(
        gradient: const LinearGradient(colors: [Color(0xFFE11D48), Color(0xFFBE123C)]),
        borderRadius: BorderRadius.circular(24),
        boxShadow: [
          BoxShadow(
            color: const Color(0xFFE11D48).withValues(alpha: 0.4),
            blurRadius: 24,
            offset: const Offset(0, 8),
          ),
        ],
      ),
      child: Column(
        children: [
          const Text(
            'IMPACT / FALL DETECTED!',
            style: TextStyle(
              color: Colors.white,
              fontSize: 13,
              fontWeight: FontWeight.w800,
              letterSpacing: 1.2,
            ),
          ),
          const SizedBox(height: 6),
          Text(
            'Sending SOS & Family SMS in $_secondsLeft s...',
            style: const TextStyle(
              color: Colors.white,
              fontSize: 24,
              fontWeight: FontWeight.w900,
            ),
          ),
          const SizedBox(height: 14),
          SizedBox(
            width: double.infinity,
            child: ElevatedButton.icon(
              onPressed: _cancelSos,
              style: ElevatedButton.styleFrom(
                backgroundColor: Colors.white,
                foregroundColor: const Color(0xFFBE123C),
                padding: const EdgeInsets.symmetric(vertical: 15),
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
              ),
              icon: const Icon(Icons.cancel_rounded),
              label: const Text(
                "I'M OK — CANCEL SOS",
                style: TextStyle(fontWeight: FontWeight.w900, fontSize: 15),
              ),
            ),
          ),
        ],
      ),
    );
  }
}
