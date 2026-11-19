/// Client de l'API EcoAlert.
///
/// Sessions (même règles que le site, mode « mobile » du serveur) :
/// - jeton d'accès (15 min) gardé en MÉMOIRE seulement ;
/// - jeton de renouvellement (30 jours) dans le stockage sécurisé du téléphone (Keystore Android),
///   jamais dans les préférences en clair ; remplacé à chaque renouvellement (rotation côté serveur) ;
/// - sur une réponse 401, un seul renouvellement est tenté, puis la requête est rejouée.
library;

import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;

import 'config.dart';
import 'i18n.dart';
import 'models.dart';

class ApiError implements Exception {
  final int status;
  final String message;
  final String? code;
  final dynamic data;
  ApiError(this.status, this.message, {this.code, this.data});
  @override
  String toString() => message;
}

/// Stockage du jeton de renouvellement (remplaçable dans les tests).
abstract class TokenStore {
  Future<String?> read();
  Future<void> write(String? token);
}

class SecureTokenStore implements TokenStore {
  static const _key = 'ap_refresh';
  final _s = const FlutterSecureStorage();
  @override
  Future<String?> read() => _s.read(key: _key);
  @override
  Future<void> write(String? token) => token == null ? _s.delete(key: _key) : _s.write(key: _key, value: token);
}

class MemoryTokenStore implements TokenStore {
  String? value;
  @override
  Future<String?> read() async => value;
  @override
  Future<void> write(String? token) async => value = token;
}

class Api {
  Api({http.Client? client, TokenStore? store, String? baseUrl})
      : _http = client ?? http.Client(),
        store = store ?? SecureTokenStore(),
        baseUrl = baseUrl ?? Config.apiUrl;

  final http.Client _http;
  final TokenStore store;
  final String baseUrl;
  String? accessToken;
  AppUser? user;
  Future<bool>? _refreshing;

  /// Appelé quand la session est perdue (l'application revient à l'écran de connexion).
  void Function()? onSessionLost;

  bool get loggedIn => accessToken != null && user != null;

  Uri _u(String path, [Map<String, String>? q]) => Uri.parse(baseUrl + path).replace(queryParameters: q);

  // ---------- Session ----------
  Future<AppUser> login(String email, String password, {String? otp}) async {
    final d = await _send('POST', '/api/auth/login',
        body: {'email': email.trim().toLowerCase(), 'password': password, 'client': 'mobile', if (otp != null && otp.isNotEmpty) 'otp': otp},
        auth: false);
    return _takeSession(d);
  }

  Future<AppUser> _takeSession(dynamic d) async {
    accessToken = d['access_token'] as String;
    user = AppUser.fromJson(d['user']);
    await store.write(d['refresh_token'] as String?);
    return user!;
  }

  /// Au démarrage : reprend la session si un jeton de renouvellement valide est stocké.
  Future<bool> restore() async {
    if (await store.read() == null) return false;
    return refresh();
  }

  Future<bool> refresh() {
    return _refreshing ??= _doRefresh().whenComplete(() => _refreshing = null);
  }

  Future<bool> _doRefresh() async {
    final token = await store.read();
    if (token == null) return false;
    try {
      final d = await _send('POST', '/api/auth/refresh', body: {'refresh_token': token}, auth: false);
      await _takeSession(d);
      return true;
    } on ApiError catch (e) {
      if (e.status == 401) await _clear();          // jeton refusé : vraie fin de session
      return false;                                 // serveur injoignable : on garde le jeton
    }
  }

  Future<void> logout() async {
    final token = await store.read();
    try {
      if (token != null) await _send('POST', '/api/auth/logout', body: {'refresh_token': token}, auth: false);
    } catch (_) {}
    await _clear();
  }

  /// Droit à l'effacement (citoyens) : le serveur efface le compte, puis la session locale est oubliée.
  Future<void> deleteAccount(String password) async {
    await post('/api/me/delete', {'password': password});
    await _clear();
  }

  Future<void> _clear() async {
    accessToken = null;
    user = null;
    await store.write(null);
  }

  Future<Map<String, dynamic>> register(String name, String email, String password) async =>
      Map<String, dynamic>.from(await _send('POST', '/api/auth/register',
          body: {'name': name.trim(), 'email': email.trim().toLowerCase(), 'password': password}, auth: false));

  Future<void> forgotPassword(String email) =>
      _send('POST', '/api/auth/forgot-password', body: {'email': email.trim().toLowerCase()}, auth: false);

  Future<void> resendVerification(String email) =>
      _send('POST', '/api/auth/resend-verification', body: {'email': email.trim().toLowerCase()}, auth: false);

  // ---------- Requêtes ----------
  Future<dynamic> get(String path, [Map<String, String>? q]) => _send('GET', path, query: q);
  Future<dynamic> post(String path, [Object? body]) => _send('POST', path, body: body);

  Future<dynamic> _send(String method, String path,
      {Object? body, Map<String, String>? query, bool auth = true, Uint8List? bytes, String? contentType, bool retried = false}) async {
    final req = http.Request(method, _u(path, query));
    if (bytes != null) {
      req.headers['Content-Type'] = contentType ?? 'application/octet-stream';
      req.bodyBytes = bytes;
    } else if (body != null) {
      req.headers['Content-Type'] = 'application/json';
      req.body = jsonEncode(body);
    }
    if (auth && accessToken != null) req.headers['Authorization'] = 'Bearer $accessToken';
    http.Response r;
    try {
      r = await http.Response.fromStream(await _http.send(req)).timeout(const Duration(seconds: 30));
    } catch (_) {
      throw ApiError(0, tr('server_unreachable'));
    }
    if (r.statusCode == 401 && auth && !retried && await refresh()) {
      return _send(method, path, body: body, query: query, auth: auth, bytes: bytes, contentType: contentType, retried: true);
    }
    dynamic data;
    if (r.bodyBytes.isNotEmpty && (r.headers['content-type'] ?? '').contains('json')) {
      data = jsonDecode(utf8.decode(r.bodyBytes));
    }
    if (r.statusCode >= 400) {
      if (r.statusCode == 401 && auth) {
        await _clear();
        onSessionLost?.call();
      }
      throw _error(r.statusCode, data);
    }
    return data ?? (r.statusCode == 204 ? null : r.bodyBytes);
  }

  ApiError _error(int status, dynamic data) {
    final d = data is Map ? data['detail'] : null;
    if (d is String) return ApiError(status, serverMessage(d), data: data);
    if (d is Map) {
      return ApiError(status, serverMessage((d['message'] ?? '').toString()), code: d['code']?.toString(), data: d);
    }
    if (d is List && d.isNotEmpty && d.first is Map) {
      // erreurs de validation : on montre le premier message
      return ApiError(status, (d.first['msg'] ?? tr('error_n', {'n': '$status'})).toString(), data: d);
    }
    return ApiError(status, tr('error_n', {'n': '$status'}), data: data);
  }

  // ---------- Fonctions métier ----------
  Future<List<Incident>> incidents({bool includeResolved = false}) async {
    final d = await _send('GET', '/api/incidents', query: {if (includeResolved) 'include_resolved': 'true'}, auth: false);
    return (d as List).map((e) => Incident.fromJson(e)).toList();
  }

  Future<Map<String, dynamic>> report(String type, String description, double lat, double lng) async =>
      Map<String, dynamic>.from(await post('/api/reports', {'type': type, 'description': description, 'lat': lat, 'lng': lng}));

  Future<Map<String, dynamic>> confirm(int incidentId) async =>
      Map<String, dynamic>.from(await post('/api/incidents/$incidentId/confirm'));

  Future<void> uploadPhoto(int incidentId, Uint8List data, String mime) =>
      _send('POST', '/api/incidents/$incidentId/attachments', bytes: data, contentType: mime);

  Future<Uint8List> photoBytes(String url) async => await _send('GET', url) as Uint8List;

  Future<List<Incident>> myReports() async =>
      ((await get('/api/me/reports')) as List).map((e) => Incident.fromJson(e)).toList();

  Future<List<AppNotification>> notifications() async =>
      ((await get('/api/me/notifications')) as List).map((e) => AppNotification.fromJson(e)).toList();

  Future<void> markNotificationsRead() => post('/api/me/notifications/read');

  Future<Map<String, dynamic>> history(int id) async => Map<String, dynamic>.from(await get('/api/incidents/$id/history'));
  Future<List<dynamic>> comments(int id) async => await get('/api/incidents/$id/comments') as List;
  Future<List<dynamic>> attachments(int id) async => await get('/api/incidents/$id/attachments') as List;
  Future<void> addComment(int id, String body, {bool? internal}) =>
      post('/api/incidents/$id/comments', {'body': body, 'internal': ?internal});

  // ---------- Espace agent (STEG, SONEDE, administrateur) ----------
  Future<List<Incident>> agentIncidents() async =>
      ((await get('/api/agent/incidents')) as List).map((e) => Incident.fromJson(e)).toList();

  Future<Incident> transition(int id, String to, String note) async =>
      Incident.fromJson(Map<String, dynamic>.from(await post('/api/incidents/$id/transition', {'to': to, 'note': note})));

  Future<Map<String, dynamic>> anomalies() async => Map<String, dynamic>.from(await get('/api/agent/anomalies'));
  Future<List<dynamic>> teams() async => await get('/api/teams') as List;
  Future<List<dynamic>> interventions(int id) async => await get('/api/incidents/$id/interventions') as List;

  Future<void> createIntervention(int id, int teamId, String description, int? etaAt) =>
      post('/api/incidents/$id/interventions', {'team_id': teamId, 'description': description, 'eta_at': ?etaAt});

  /// Photo d'un agent : visible des citoyens concernés (preuve de réparation) ou des agents seulement.
  Future<void> uploadAgentPhoto(int incidentId, Uint8List data, String mime, {required bool forReporters}) =>
      _send('POST', '/api/incidents/$incidentId/attachments',
          query: {'visibility': forReporters ? 'reporters' : 'agents'}, bytes: data, contentType: mime);
}
