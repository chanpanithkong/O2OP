import 'dart:convert';
import 'dart:math';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';
import 'config.dart';

class ApiException implements Exception {
  final int statusCode;
  final String code;
  final String message;
  final dynamic details;

  const ApiException(this.statusCode, this.code, this.message, [this.details]);

  @override
  String toString() => '[$code] $message';
}

/// Shared HTTP client for KampuShop O2O `/api/v1` supporting guest tokens, buyer JWTs, and staff/rider JWTs.
class KsoApiClient {
  static const _kGuestKey = 'kso_guest_token';
  static const _kBuyerTokenKey = 'kso_buyer_access';
  static const _kBuyerSubjectKey = 'kso_buyer_subject';
  static const _kStaffTokenKey = 'kso_staff_access';

  final http.Client _http;
  final String baseUrl;
  final Random _rng = Random.secure();

  KsoApiClient({http.Client? client, String? baseUrl})
      : _http = client ?? http.Client(),
        baseUrl = (baseUrl ?? AppConfig.apiBaseUrl).replaceAll(RegExp(r'/$'), '');

  String newIdempotencyKey([String prefix = 'mob']) {
    final ts = DateTime.now().millisecondsSinceEpoch.toRadixString(36);
    final rand = List.generate(12, (_) => _rng.nextInt(36).toRadixString(36)).join();
    return '$prefix-$ts-$rand';
  }

  Future<String> _ensureGuestToken() async {
    final prefs = await SharedPreferences.getInstance();
    final existing = prefs.getString(_kGuestKey);
    if (existing != null && existing.isNotEmpty) return existing;

    final res = await _http.post(Uri.parse('$baseUrl/auth/guest'));
    final data = _unwrap(res);
    final tok = (data['guest_token'] ?? '').toString();
    if (tok.isNotEmpty) {
      await prefs.setString(_kGuestKey, tok);
    }
    return tok;
  }

  Future<void> saveBuyerSession(String token, {String? subjectId}) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_kBuyerTokenKey, token);
    if (subjectId != null && subjectId.isNotEmpty) {
      await prefs.setString(_kBuyerSubjectKey, subjectId);
    }
  }

  Future<void> clearBuyerSession() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove(_kBuyerTokenKey);
    await prefs.remove(_kBuyerSubjectKey);
  }

  Future<String?> getBuyerToken() async {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getString(_kBuyerTokenKey);
  }

  Future<String?> getBuyerSubjectId() async {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getString(_kBuyerSubjectKey);
  }

  Future<void> saveStaffToken(String token) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_kStaffTokenKey, token);
  }

  Future<void> clearStaffToken() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove(_kStaffTokenKey);
  }

  Future<String?> getStaffToken() async {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getString(_kStaffTokenKey);
  }

  Future<dynamic> get(String path, {bool staffAuth = false}) =>
      _request('GET', path, staffAuth: staffAuth);

  Future<dynamic> post(
    String path, {
    Map<String, dynamic>? body,
    bool staffAuth = false,
    String? idempotencyKey,
  }) =>
      _request('POST', path, body: body, staffAuth: staffAuth, idempotencyKey: idempotencyKey);

  Future<dynamic> put(
    String path, {
    Map<String, dynamic>? body,
    bool staffAuth = false,
  }) =>
      _request('PUT', path, body: body, staffAuth: staffAuth);

  Future<dynamic> delete(String path, {bool staffAuth = false}) =>
      _request('DELETE', path, staffAuth: staffAuth);

  Future<dynamic> _request(
    String method,
    String path, {
    Map<String, dynamic>? body,
    bool staffAuth = false,
    String? idempotencyKey,
  }) async {
    final headers = <String, String>{
      'Accept': 'application/json',
      if (body != null) 'Content-Type': 'application/json',
      if (idempotencyKey != null) 'Idempotency-Key': idempotencyKey,
    };

    if (staffAuth) {
      final token = await getStaffToken();
      if (token != null && token.isNotEmpty) {
        headers['Authorization'] = 'Bearer $token';
      }
    } else {
      headers['X-Guest-Token'] = await _ensureGuestToken();
      final token = await getBuyerToken();
      if (token != null && token.isNotEmpty) {
        headers['Authorization'] = 'Bearer $token';
      }
    }

    final uri = Uri.parse('$baseUrl$path');
    final encoded = body == null ? null : jsonEncode(body);
    late http.Response res;
    switch (method) {
      case 'POST':
        res = await _http.post(uri, headers: headers, body: encoded);
        break;
      case 'PUT':
        res = await _http.put(uri, headers: headers, body: encoded);
        break;
      case 'DELETE':
        res = await _http.delete(uri, headers: headers);
        break;
      default:
        res = await _http.get(uri, headers: headers);
    }
    return _unwrap(res);
  }

  dynamic _unwrap(http.Response res) {
    final decoded = res.body.isEmpty ? <String, dynamic>{} : jsonDecode(res.body);
    if (res.statusCode >= 200 && res.statusCode < 300) {
      if (decoded is Map<String, dynamic> && decoded.containsKey('data')) {
        return decoded['data'];
      }
      return decoded;
    }
    String code = 'ERR_HTTP_${res.statusCode}';
    String message = 'Request failed (${res.statusCode})';
    dynamic details;
    if (decoded is Map<String, dynamic> && decoded['error'] is Map<String, dynamic>) {
      final err = decoded['error'] as Map<String, dynamic>;
      code = (err['code'] ?? code).toString();
      message = (err['message'] ?? message).toString();
      details = err['details'];
    }
    throw ApiException(res.statusCode, code, message, details);
  }
}
