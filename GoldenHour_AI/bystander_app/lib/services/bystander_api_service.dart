import 'dart:convert';
import 'dart:typed_data';
import 'package:http/http.dart' as http;

import '../config/api_config.dart';
import '../models/emergency_models.dart';

/// HTTP client for Bystander emergency reporting and live status tracking.
class BystanderApiService {
  final http.Client _client;
  final String? _customBaseUrl;

  BystanderApiService({http.Client? client, String? baseUrl})
      : _client = client ?? http.Client(),
        _customBaseUrl = baseUrl;

  String get baseUrl => _customBaseUrl ?? ApiConfig.baseUrl;

  static const Duration _requestTimeout = Duration(seconds: 25);

  Future<Map<String, dynamic>> submitIdempotentReportV2({
    required String clientEventId,
    required String text,
    required String language,
    double? latitude,
    double? longitude,
  }) async {
    final uri = Uri.parse('$baseUrl/reports');
    final response = await _client
        .post(
          uri,
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({
            'client_event_id': clientEventId,
            'source': 'app_sos',
            'language': language,
            'raw_transcript': text,
            'latitude': latitude,
            'longitude': longitude,
          }),
        )
        .timeout(_requestTimeout);

    if (response.statusCode >= 200 && response.statusCode < 300) {
      return jsonDecode(response.body) as Map<String, dynamic>;
    }
    throw Exception(_extractError(response));
  }

  Future<BystanderReportResponse> reportText({
    required String text,
    required String language,
    required double latitude,
    required double longitude,
  }) async {
    final uri = Uri.parse('$baseUrl/bystander/report-text');
    final response = await _client
        .post(
          uri,
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({
            'text': text,
            'language': language,
            'latitude': latitude,
            'longitude': longitude,
          }),
        )
        .timeout(_requestTimeout);

    if (response.statusCode >= 200 && response.statusCode < 300) {
      return BystanderReportResponse.fromJson(
        jsonDecode(response.body) as Map<String, dynamic>,
      );
    }
    throw Exception(_extractError(response));
  }

  Future<BystanderReportResponse> reportVoice({
    required String filePath,
    required String language,
    required double latitude,
    required double longitude,
  }) async {
    final uri = Uri.parse('$baseUrl/bystander/report-voice');
    final request = http.MultipartRequest('POST', uri)
      ..fields['language'] = language
      ..fields['latitude'] = latitude.toString()
      ..fields['longitude'] = longitude.toString()
      ..files.add(await http.MultipartFile.fromPath('audio', filePath));

    final streamed = await _client.send(request).timeout(_requestTimeout);
    final response = await http.Response.fromStream(streamed).timeout(_requestTimeout);

    if (response.statusCode >= 200 && response.statusCode < 300) {
      return BystanderReportResponse.fromJson(
        jsonDecode(response.body) as Map<String, dynamic>,
      );
    }
    throw Exception(_extractError(response));
  }

  Future<EmergencyRecord> getEmergencyStatus(int emergencyId) async {
    final uri = Uri.parse('$baseUrl/emergency/$emergencyId');
    final response = await _client.get(uri).timeout(_requestTimeout);

    if (response.statusCode >= 200 && response.statusCode < 300) {
      return EmergencyRecord.fromJson(
        jsonDecode(response.body) as Map<String, dynamic>,
      );
    }
    throw Exception(_extractError(response));
  }

  Future<FirstAidGuidance> getFirstAid({
    required String emergencyType,
    required String condition,
    required String language,
  }) async {
    final uri = Uri.parse('$baseUrl/bystander/first-aid').replace(
      queryParameters: {
        'emergency_type': emergencyType,
        'condition': condition,
        'language': language,
      },
    );
    final response = await _client.get(uri).timeout(_requestTimeout);

    if (response.statusCode >= 200 && response.statusCode < 300) {
      return FirstAidGuidance.fromJson(
        jsonDecode(response.body) as Map<String, dynamic>,
      );
    }
    throw Exception(_extractError(response));
  }

  Future<Uint8List> synthesizeSpeech({
    required String text,
    required String language,
  }) async {
    final uri = Uri.parse('$baseUrl/bystander/tts');
    final response = await _client
        .post(
          uri,
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({
            'text': text,
            'language': language,
          }),
        )
        .timeout(const Duration(seconds: 30));

    if (response.statusCode >= 200 && response.statusCode < 300) {
      return response.bodyBytes;
    }
    throw Exception(_extractError(response));
  }

  Future<Map<String, dynamic>> triggerAutoSos({
    required String triggerSource,
    required double latitude,
    required double longitude,
    required double peakGForce,
    required double peakRotationRadS,
    required List<Map<String, String>> familyContacts,
  }) async {
    final uri = Uri.parse('$baseUrl/bystander/auto-sos');
    final response = await _client
        .post(
          uri,
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({
            'trigger_source': triggerSource,
            'latitude': latitude,
            'longitude': longitude,
            'peak_g_force': peakGForce,
            'peak_rotation_rad_s': peakRotationRadS,
            'family_contacts': familyContacts,
          }),
        )
        .timeout(_requestTimeout);

    if (response.statusCode >= 200 && response.statusCode < 300) {
      return jsonDecode(response.body) as Map<String, dynamic>;
    }
    throw Exception(_extractError(response));
  }

  String _extractError(http.Response response) {
    try {
      final decoded = jsonDecode(response.body);
      if (decoded is Map<String, dynamic> && decoded['detail'] != null) {
        return decoded['detail'].toString();
      }
    } catch (_) {}
    return 'Request failed with status ${response.statusCode}';
  }
}
