import 'dart:convert';

// Uses Flutter's bundled package:web (same pattern as web_audio_player_web.dart).
// ignore: depend_on_referenced_packages
import 'package:web/web.dart' as web;

/// Persistent localStorage-backed offline SOS queue for Flutter Web (survives tab reload).
class OfflineQueueStore {
  static const String _storageKey = 'goldenhour_flutter_offline_sos_v1';

  Future<void> saveDraft(Map<String, dynamic> draft) async {
    web.window.localStorage.setItem(_storageKey, jsonEncode(draft));
  }

  Future<Map<String, dynamic>?> loadDraft() async {
    try {
      final raw = web.window.localStorage.getItem(_storageKey);
      if (raw == null || raw.trim().isEmpty) return null;
      return jsonDecode(raw) as Map<String, dynamic>;
    } catch (_) {
      return null;
    }
  }

  Future<void> clearDraft() async {
    web.window.localStorage.removeItem(_storageKey);
  }
}
