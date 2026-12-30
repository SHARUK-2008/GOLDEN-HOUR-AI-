import 'dart:convert';
import 'dart:io';

import 'package:path_provider/path_provider.dart';

/// Persistent file-backed offline SOS queue for Android/Desktop (survives app restart).
class OfflineQueueStore {
  static const String _fileName = 'goldenhour_offline_sos.json';

  Future<File> _getFile() async {
    final dir = await getApplicationDocumentsDirectory();
    return File('${dir.path}/$_fileName');
  }

  Future<void> saveDraft(Map<String, dynamic> draft) async {
    final f = await _getFile();
    await f.writeAsString(jsonEncode(draft));
  }

  Future<Map<String, dynamic>?> loadDraft() async {
    try {
      final f = await _getFile();
      if (!await f.exists()) return null;
      final raw = await f.readAsString();
      if (raw.trim().isEmpty) return null;
      return jsonDecode(raw) as Map<String, dynamic>;
    } catch (_) {
      return null;
    }
  }

  Future<void> clearDraft() async {
    try {
      final f = await _getFile();
      if (await f.exists()) await f.delete();
    } catch (_) {}
  }
}
