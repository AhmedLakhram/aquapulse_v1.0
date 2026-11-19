import 'dart:convert';

import 'package:aquapulse_tn/api.dart';
import 'package:aquapulse_tn/i18n.dart';
import 'package:aquapulse_tn/models.dart';
import 'package:aquapulse_tn/risk.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

const _user = {'id': 7, 'email': 'c@test.tn', 'name': 'Citoyen Test', 'role': 'citizen'};

http.Response _json(Object body, [int status = 200]) =>
    http.Response.bytes(utf8.encode(jsonEncode(body)), status, headers: {'content-type': 'application/json'});

Map<String, dynamic> _session(String access, String refresh) =>
    {'access_token': access, 'token': access, 'refresh_token': refresh, 'user': _user};

Map<String, dynamic> _incident(int id, {String state = 'reported', String src = 'citizen'}) => {
      'id': id, 'net': 'elec', 'kind': "Coupure d'électricité", 'src': src, 'gov': 'Tunis', 'place': 'Lafayette',
      'lat': 36.8125, 'lng': 10.1825, 'level': 'low', 'users': 2, 'eta': 'Non estimé', 'state': state,
      'status': 'Signalé', 'desc': 'Plus de courant', 't': 1, 'approx': true, 'delegation': 'باب بحر',
    };

void main() {
  setUp(() => currentLang = 'fr');

  test('connexion en mode mobile : jeton de renouvellement gardé dans le stockage sécurisé', () async {
    late Map<String, dynamic> sent;
    final api = Api(
      baseUrl: 'http://x',
      store: MemoryTokenStore(),
      client: MockClient((r) async {
        sent = jsonDecode(r.body) as Map<String, dynamic>;
        return _json(_session('acc1', 'ref1'));
      }),
    );
    final u = await api.login(' C@Test.tn ', 'secret-1');
    expect(sent['client'], 'mobile');
    expect(sent['email'], 'c@test.tn');
    expect(u.isCitizen, isTrue);
    expect(api.accessToken, 'acc1');
    expect(await api.store.read(), 'ref1');
  });

  test('401 : un seul renouvellement (avec rotation du jeton), puis la requête est rejouée', () async {
    final store = MemoryTokenStore()..value = 'ref1';
    var refreshes = 0;
    final api = Api(
      baseUrl: 'http://x',
      store: store,
      client: MockClient((r) async {
        if (r.url.path == '/api/auth/refresh') {
          refreshes++;
          expect(jsonDecode(r.body)['refresh_token'], 'ref1');
          return _json(_session('acc2', 'ref2'));
        }
        if (r.headers['Authorization'] == 'Bearer acc2') return _json([]);
        return _json({'detail': 'Session invalide ou expirée'}, 401);
      }),
    )..accessToken = 'acc-expire';
    expect(await api.myReports(), isEmpty);
    expect(refreshes, 1);
    expect(store.value, 'ref2');
  });

  test('renouvellement refusé : la session est effacée et l\'écran de connexion revient', () async {
    final store = MemoryTokenStore()..value = 'vieux';
    var lost = false;
    final api = Api(
      baseUrl: 'http://x',
      store: store,
      client: MockClient((r) async => _json({'detail': 'Session expirée. Reconnectez-vous.'}, 401)),
    )
      ..accessToken = 'acc'
      ..onSessionLost = () => lost = true;
    await expectLater(api.myReports(), throwsA(isA<ApiError>().having((e) => e.status, 'status', 401)));
    expect(store.value, isNull);
    expect(api.accessToken, isNull);
    expect(lost, isTrue);
  });

  test('serveur injoignable : on garde le jeton (pas de déconnexion hors ligne)', () async {
    final store = MemoryTokenStore()..value = 'ref1';
    final api = Api(baseUrl: 'http://x', store: store, client: MockClient((r) async => throw Exception('réseau')));
    expect(await api.restore(), isFalse);
    expect(store.value, 'ref1');
  });

  test('suppression du compte : mot de passe envoyé, session locale effacée ; refus traduit', () async {
    late Map<String, dynamic> sent;
    var ok = false;
    final store = MemoryTokenStore();
    final api = Api(
      baseUrl: 'http://x',
      store: store,
      client: MockClient((r) async {
        if (r.url.path.endsWith('/login')) return _json(_session('acc1', 'ref1'));
        sent = jsonDecode(r.body) as Map<String, dynamic>;
        return ok ? _json({'ok': true}) : _json({'detail': 'Mot de passe incorrect.'}, 400);
      }),
    );
    await api.login('c@test.tn', 'secret-1');
    currentLang = 'ar';
    await expectLater(api.deleteAccount('faux'),
        throwsA(isA<ApiError>().having((e) => e.message, 'message', 'كلمة المرور غير صحيحة.')));
    expect(api.user, isNotNull);                       // refus : rien n'est effacé
    ok = true;
    await api.deleteAccount('secret-1');
    expect(sent['password'], 'secret-1');
    expect(api.user, isNull);
    expect(api.accessToken, isNull);
    expect(await store.read(), isNull);
  });

  test('erreurs du serveur : message, code, traduction arabe', () async {
    final api = Api(
      baseUrl: 'http://x',
      store: MemoryTokenStore(),
      client: MockClient((r) async => r.url.path.endsWith('login')
          ? _json({'detail': {'code': 'mfa_required', 'message': 'Saisissez le code à 6 chiffres de votre application d\'authentification.'}}, 401)
          : _json({'detail': 'E-mail ou mot de passe incorrect'}, 401)),
    );
    await expectLater(api.login('a@b.tn', 'x'), throwsA(isA<ApiError>().having((e) => e.code, 'code', 'mfa_required')));
    currentLang = 'ar';
    await expectLater(api.register('Nom', 'a@b.tn', 'x'),
        throwsA(isA<ApiError>().having((e) => e.message, 'message', 'البريد الإلكتروني أو كلمة المرور غير صحيحة')));
  });

  test('envoi de photo : fichier brut avec son type, jamais de formulaire', () async {
    late http.Request req;
    final api = Api(
      baseUrl: 'http://x',
      store: MemoryTokenStore(),
      client: MockClient((r) async {
        req = r;
        return _json({'id': 1}, 201);
      }),
    )..accessToken = 'acc';
    await api.uploadPhoto(12, utf8.encode('img'), 'image/jpeg');
    expect(req.url.path, '/api/incidents/12/attachments');
    expect(req.headers['Content-Type'], 'image/jpeg');
    expect(req.headers['Authorization'], 'Bearer acc');
    expect(req.bodyBytes, utf8.encode('img'));
  });

  test('incidents publics : lecture des champs de la phase 3', () async {
    final api = Api(
      baseUrl: 'http://x',
      store: MemoryTokenStore(),
      client: MockClient((r) async => _json([_incident(1), _incident(2, state: 'forecast', src: 'ai')])),
    );
    final list = await api.incidents();
    expect(list.first.isOpen, isTrue);
    expect(list.first.delegation, 'باب بحر');
    expect(list.first.approx, isTrue);
    expect(list.last.isForecast, isTrue);
    expect(list.last.isOpen, isFalse);
    currentLang = 'ar';
    expect(list.first.stateLabel, 'تم الإبلاغ');
    expect(list.first.kindLabel, 'انقطاع الكهرباء');
  });

  test('toutes les phrases existent en français et en arabe', () {
    expect(missingTranslations(), isEmpty);
  });

  test('durées relatives', () {
    final now = DateTime(2026, 11, 15, 12);
    int before(Duration d) => now.subtract(d).millisecondsSinceEpoch;
    expect(ago(before(const Duration(seconds: 20)), now), "à l'instant");
    expect(ago(before(const Duration(minutes: 5)), now), 'il y a 5 min');
    expect(ago(before(const Duration(hours: 3)), now), 'il y a 3 h');
    expect(ago(before(const Duration(days: 4)), now), 'il y a 4 j');
  });

  test("indice de risque : mêmes règles que le site (chaleur, rafales, incidents) et aucune météo inventée", () {
    final now = DateTime.fromMillisecondsSinceEpoch(1700000000000);
    Incident inc(int id, String src, Duration age) => Incident.fromJson({
          ..._incident(id, src: src), 't': now.subtract(age).millisecondsSinceEpoch, 'state': 'reported'});
    final incidents = [inc(1, 'citizen', const Duration(hours: 1)), inc(2, 'official', const Duration(hours: 30))];
    const hot = Weather(tmax: 41, tmin: 25, gust: 60, rain: 0, code: 0);
    final r = assess('Tunis', 'elec', hot, incidents, now: now);
    // 5 + 35 (forte chaleur) + 18 (rafales fortes) + 16 (2 incidents actifs) + 4 (1 signalement < 6 h)
    expect(r.score, 78);
    expect(r.level, 'high');
    expect(r.factors.first.pts, 35);
    final noWx = assess('Tunis', 'elec', null, incidents, now: now);
    expect(noWx.score, 25);                                   // seulement le terrain : aucune météo supposée
    expect(assess('Sfax', 'water', null, incidents, now: now).score, 5);
  });

  test('Open-Meteo injoignable : pas de météo (null), jamais de valeurs simulées', () async {
    final wx = await fetchWeather([const Gov('Tunis', 36.8, 10.18)], client: MockClient((r) async => http.Response('', 503)));
    expect(wx, isNull);
  });
}
