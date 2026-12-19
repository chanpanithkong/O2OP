import 'dart:convert';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';
import 'config.dart';

class ApiException implements Exception {
  final int statusCode;
  final String code;
  final String message;

  const ApiException(this.statusCode, this.code, this.message);

  @override
  String toString() => '[$code] $message';
}

/// Shared HTTP client for KSO `/api/v1` supporting guest tokens, buyer JWTs, and staff/rider JWTs.
class KsoApiClient {
  static const _kGuestKey = 'kso_guest_token';
  static const _kBuyerTokenKey = 'kso_buyer_access';
  static const _kStaffTokenKey = 'kso_staff_access';

  final http.Client _http;
  final String baseUrl;

  KsoApiClient({http.Client? client, String? baseUrl})
      : _http = client ?? http.Client(),
        baseUrl = (baseUrl ?? AppConfig.apiBaseUrl).replaceAll(RegExp(r'/$'), '');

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

  Future<void> saveBuyerToken(String token) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_kBuyerTokenKey, token);
  }

  Future<void> clearBuyerToken() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove(_kBuyerTokenKey);
  }

  Future<String?> getBuyerToken() async {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getString(_kBuyerTokenKey);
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

  Future<dynamic> post(String path, {Map<String, dynamic>? body, bool staffAuth = false, String? idempotencyKey}) =>
      _request('POST', path, body: body, staffAuth: staffAuth, idempotencyKey: idempotencyKey);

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
    late http.Response res;
    if (method == 'POST') {
      res = await _http.post(uri, headers: headers, body: body == null ? null : jsonEncode(body));
    } else {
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
    if (decoded is Map<String, dynamic> && decoded['error'] is Map<String, dynamic>) {
      final err = decoded['error'] as Map<String, dynamic>;
      code = (err['code'] ?? code).toString();
      message = (err['message'] ?? message).toString();
    }
    throw ApiException(res.statusCode, code, message);
  }
}
