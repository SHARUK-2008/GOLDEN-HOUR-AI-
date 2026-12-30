import 'dart:convert';
import 'dart:math';

import 'package:flutter/services.dart';

/// Pure-Dart offline red-flag-first + BM25 first-aid matcher backed by the
/// bundled versioned KB exported from backend/services/first_aid_service.py.
/// Zero external packages or internet connectivity required.
class OfflineTriageService {
  Map<String, dynamic>? _bundle;

  Future<void> ensureLoaded() async {
    if (_bundle != null) return;
    final raw = await rootBundle.loadString('assets/data/first_aid_offline.json');
    _bundle = jsonDecode(raw) as Map<String, dynamic>;
  }

  List<String> _tokenize(String text) {
    final matches = RegExp(r'[\w\u0B80-\u0BFF\u0C00-\u0C7F\u0900-\u097F]+')
        .allMatches(text.toLowerCase());
    return matches.map((m) => m.group(0)!).toList();
  }

  bool _isNegated(String combined, String category) {
    final negs = (_bundle?['negation_patterns'] as Map<String, dynamic>?) ?? {};
    final list = (negs[category] as List<dynamic>?) ?? const [];
    for (final p in list) {
      if (RegExp(p.toString(), caseSensitive: false).hasMatch(combined)) {
        return true;
      }
    }
    return false;
  }

  Future<Map<String, dynamic>> lookupOffline({
    required String queryText,
    String language = 'en',
  }) async {
    await ensureLoaded();
    final bundle = _bundle!;
    final categories = bundle['categories'] as Map<String, dynamic>;
    final priority =
        (bundle['priority_order'] as List<dynamic>).map((e) => e.toString()).toList();
    final redFlags =
        (bundle['critical_red_flag_patterns'] as List<dynamic>).map((e) => e.toString()).toList();
    final combined = queryText.toLowerCase();

    String matched = 'general_emergency';
    String reason = 'safe_general_fallback';

    // 1. Priority red-flag rules always execute before keyword/BM25 retrieval (P0.1).
    for (final pat in redFlags) {
      if (RegExp(pat, caseSensitive: false).hasMatch(combined)) {
        matched = 'cardiac_arrest';
        reason = 'offline_red_flag_priority';
        break;
      }
    }

    // 2. Priority keyword check honoring negation.
    if (reason == 'safe_general_fallback') {
      for (final cat in priority) {
        if (cat == 'general_emergency' || _isNegated(combined, cat)) continue;
        final kws = ((categories[cat] as Map<String, dynamic>)['keywords'] as List<dynamic>)
            .map((e) => e.toString().toLowerCase());
        if (kws.any((k) => combined.contains(k))) {
          matched = cat;
          reason = 'offline_priority_keyword';
          break;
        }
      }
    }

    // 3. Lightweight BM25 fallback for code-mixed/partial queries.
    if (reason == 'safe_general_fallback') {
      final qTokens = _tokenize(combined);
      final docs = <String, List<String>>{};
      for (final cat in priority) {
        if (cat == 'general_emergency' || _isNegated(combined, cat)) continue;
        final entry = categories[cat] as Map<String, dynamic>;
        final kwText = ((entry['keywords'] as List<dynamic>).join(' '));
        docs[cat] = _tokenize('$kwText ${(entry['en'] as Map<String, dynamic>)['title']}');
      }
      if (qTokens.isNotEmpty && docs.isNotEmpty) {
        final avgdl = docs.values.fold<int>(0, (s, d) => s + d.length) / docs.length;
        double bestScore = 0.0;
        String? bestCat;
        for (final entry in docs.entries) {
          final counts = <String, int>{};
          for (final t in entry.value) {
            counts[t] = (counts[t] ?? 0) + 1;
          }
          final dl = entry.value.length;
          double score = 0.0;
          for (final q in qTokens) {
            final tf = counts[q] ?? 0;
            if (tf == 0) continue;
            final df = docs.values.where((d) => d.contains(q)).length;
            final idf = log(1.0 + (docs.length - df + 0.5) / (df + 0.5));
            score += idf * (tf * 2.5) / (tf + 1.5 * (0.25 + 0.75 * dl / max(avgdl, 1.0)));
          }
          if (score > bestScore) {
            bestScore = score;
            bestCat = entry.key;
          }
        }
        if (bestCat != null && bestScore > 0.3) {
          matched = bestCat;
          reason = 'offline_bm25_retrieval';
        }
      }
    }

    final catMap = categories[matched] as Map<String, dynamic>;
    final localized = (catMap[language] ?? catMap['en']) as Map<String, dynamic>;
    return {
      'category': matched,
      'title': localized['title'],
      'language': language,
      'steps': List<String>.from(localized['steps'] as List<dynamic>),
      'warnings': List<String>.from(localized['warnings'] as List<dynamic>),
      'source': 'offline_validated_kb@${bundle['card_version']}',
      'card_version': bundle['card_version'],
      'review_status': bundle['review_status'],
      'match_reason': reason,
    };
  }
}
