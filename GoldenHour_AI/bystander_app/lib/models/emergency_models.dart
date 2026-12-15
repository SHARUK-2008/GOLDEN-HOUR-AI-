/// Data models for GoldenHour AI bystander emergency reporting and tracking.
class EmergencyRecord {
  final int emergencyId;
  final String emergencyType;
  final String patientCondition;
  final String? injuryDetails;
  final double latitude;
  final double longitude;
  final String severity;
  final String status;
  final DateTime createdAt;

  const EmergencyRecord({
    required this.emergencyId,
    required this.emergencyType,
    required this.patientCondition,
    required this.injuryDetails,
    required this.latitude,
    required this.longitude,
    required this.severity,
    required this.status,
    required this.createdAt,
  });

  factory EmergencyRecord.fromJson(Map<String, dynamic> json) {
    return EmergencyRecord(
      emergencyId: json['emergency_id'] as int,
      emergencyType: json['emergency_type'] as String,
      patientCondition: json['patient_condition'] as String,
      injuryDetails: json['injury_details'] as String?,
      latitude: (json['latitude'] as num).toDouble(),
      longitude: (json['longitude'] as num).toDouble(),
      severity: json['severity'] as String,
      status: json['status'] as String,
      createdAt: DateTime.parse(json['created_at'] as String),
    );
  }
}

class FirstAidGuidance {
  final String category;
  final String title;
  final String language;
  final List<String> steps;
  final List<String> warnings;
  final String source;

  const FirstAidGuidance({
    required this.category,
    required this.title,
    required this.language,
    required this.steps,
    required this.warnings,
    required this.source,
  });

  factory FirstAidGuidance.fromJson(Map<String, dynamic> json) {
    return FirstAidGuidance(
      category: json['category'] as String,
      title: json['title'] as String,
      language: json['language'] as String,
      steps: (json['steps'] as List<dynamic>).map((e) => e.toString()).toList(),
      warnings: (json['warnings'] as List<dynamic>).map((e) => e.toString()).toList(),
      source: json['source'] as String,
    );
  }
}

class BystanderReportResponse {
  final EmergencyRecord emergency;
  final String transcript;
  final String detectedLanguage;
  final FirstAidGuidance firstAid;

  const BystanderReportResponse({
    required this.emergency,
    required this.transcript,
    required this.detectedLanguage,
    required this.firstAid,
  });

  factory BystanderReportResponse.fromJson(Map<String, dynamic> json) {
    return BystanderReportResponse(
      emergency: EmergencyRecord.fromJson(json['emergency'] as Map<String, dynamic>),
      transcript: json['transcript'] as String,
      detectedLanguage: json['detected_language'] as String,
      firstAid: FirstAidGuidance.fromJson(json['first_aid'] as Map<String, dynamic>),
    );
  }
}
